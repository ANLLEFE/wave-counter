const constraints = {
  audio: false,
  video: {
    facingMode: { ideal: "user" },
    width: { ideal: 1280 },
    height: { ideal: 720 },
    frameRate: { ideal: 30, max: 30 },
  },
};
const fallback = { audio: false, video: { facingMode: { ideal: "user" } } };
const retryDelays = [500, 1500];
const frameDeadline = 4000;

function failure(error) {
  switch (error?.name) {
    case "NotAllowedError":
    case "SecurityError":
      return "permission";
    case "NotSupportedError":
      return "unsupported";
    case "NotFoundError":
    case "OverconstrainedError":
      return "unavailable";
    default:
      return "interrupted";
  }
}

function stopTracks(stream) {
  stream?.getTracks().forEach((track) => track.stop());
}

function notify(listeners, value) {
  for (const listener of listeners) {
    try {
      listener(value);
    } catch {
      console.error("Camera observer failed");
    }
  }
}

export class CameraEngine {
  #source;
  #navigator;
  #clock;
  #wanted = false;
  #suspension = null;
  #generation = 0;
  #pending;
  #stream;
  #track;
  #unlisten;
  #releaseLease;
  #wake;
  #wakeRequest;
  #retry;
  #attempt = 0;
  #watchdog;
  #cancelFrame;
  #lastFrame;
  #sample;
  #lastMediaTime;
  #gap = null;
  #state = { status: "idle", width: 0, height: 0, fps: null };
  #listeners = new Set();
  #frames = new Set();
  #interruptions = new Set();

  constructor(source, browser = navigator, clock = globalThis) {
    this.#source = source;
    this.#navigator = browser;
    this.#clock = clock;
    this.#source.muted = true;
    this.#source.playsInline = true;
  }

  get state() {
    return this.#state;
  }

  // Consumers borrow this track. The engine alone stops it.
  get videoTrack() {
    return this.#track ?? null;
  }

  subscribe(listener) {
    this.#listeners.add(listener);
    listener(this.#state);
    return () => this.#listeners.delete(listener);
  }

  subscribeFrames(listener) {
    const subscriber = { listener, pending: false };
    this.#frames.add(subscriber);
    return () => this.#frames.delete(subscriber);
  }

  subscribeInterruptions(listener) {
    this.#interruptions.add(listener);
    if (this.#gap) listener(this.#gap);
    return () => this.#interruptions.delete(listener);
  }

  start() {
    if (!this.#wanted) {
      this.#wanted = true;
      this.#attempt = 0;
    }
    if (this.#suspension || this.#stream || this.#retry !== undefined) return this.#pending;
    if (this.#pending) {
      this.#publish("starting");
      return this.#pending;
    }
    if (!this.#navigator.mediaDevices?.getUserMedia) {
      this.#fail("unsupported");
      return;
    }
    const generation = this.#generation;
    this.#publish(this.#attempt ? "recovering" : "starting");
    this.#pending = this.#acquire(generation).finally(() => {
      this.#pending = undefined;
      // A cancelled browser permission prompt is still in flight until it settles.
      if (generation !== this.#generation && this.#wanted && !this.#suspension && !this.#stream) {
        this.start();
      }
    });
    return this.#pending;
  }

  stop() {
    this.#wanted = false;
    this.#reset();
    this.#closeGap("stopped");
    this.#publish("idle");
  }

  restart() {
    this.stop();
    return this.start();
  }

  suspend(reason) {
    if (this.#suspension === reason) return;
    this.#suspension = reason;
    if (this.#wanted) this.#openGap(reason);
    this.#reset();
    if (this.#wanted) this.#publish("paused");
  }

  resume() {
    if (!this.#suspension) return;
    this.#suspension = null;
    this.#attempt = 0;
    if (this.#wanted) this.start();
  }

  #publish(status, width = 0, height = 0, fps = null) {
    const old = this.#state;
    if (old.status === status && old.width === width && old.height === height && old.fps === fps)
      return;
    this.#state = Object.freeze({ status, width, height, fps });
    notify(this.#listeners, this.#state);
  }

  #active(generation) {
    return generation === this.#generation && this.#wanted && !this.#suspension;
  }

  async #lockCamera() {
    if (!this.#navigator.locks?.request) return () => {};
    // The lease spans the native permission prompt and all tracks it may return.
    return new Promise((resolve, reject) => {
      this.#navigator.locks
        .request("wavecounter-camera", { ifAvailable: true }, (lock) => {
          if (!lock) {
            resolve(null);
            return;
          }
          return new Promise((release) => resolve(release));
        })
        .catch(reject);
    });
  }

  async #acquire(generation) {
    let release;
    let stream;
    try {
      release = await this.#lockCamera();
      if (!this.#active(generation)) return;
      if (!release) {
        this.#fail("inUse");
        return;
      }
      try {
        stream = await this.#navigator.mediaDevices.getUserMedia(constraints);
      } catch (error) {
        if (error.name !== "OverconstrainedError" || !this.#active(generation)) throw error;
        stream = await this.#navigator.mediaDevices.getUserMedia(fallback);
      }
      if (!this.#active(generation)) return;
      const [track, extra] = stream.getVideoTracks();
      if (!track || extra || track.readyState !== "live" || stream.getAudioTracks().length) {
        this.#fail("unavailable");
        return;
      }
      this.#stream = stream;
      this.#track = track;
      this.#releaseLease = release;
      stream = release = undefined;
      const ended = () => this.#interrupt("trackEnded");
      track.addEventListener("ended", ended);
      this.#unlisten = () => track.removeEventListener("ended", ended);
      this.#source.srcObject = this.#stream;
      this.#lastFrame = this.#clock.performance.now();
      this.#watchdog = this.#clock.setInterval(() => {
        if (this.#clock.performance.now() - this.#lastFrame >= frameDeadline) {
          this.#interrupt(this.#track.muted ? "trackMuted" : "staleFrames");
        }
      }, 1000);
      // Playback can be cancelled by a reset. It must not block acquisition or retries.
      Promise.resolve(this.#source.play()).then(
        () => {
          if (this.#active(generation)) this.#observeFrames(generation);
        },
        (error) => {
          if (this.#active(generation)) {
            if (error.name === "NotAllowedError") this.#fail("playback");
            else this.#interrupt("playback");
          }
        },
      );
    } catch (error) {
      if (this.#active(generation)) {
        const status = failure(error);
        if (status === "interrupted") this.#interrupt("acquisition");
        else this.#fail(status);
      }
    } finally {
      stopTracks(stream);
      release?.();
    }
  }

  #observeFrames(generation) {
    const source = this.#source;
    const native = typeof source.requestVideoFrameCallback === "function";
    const request = native
      ? (callback) => source.requestVideoFrameCallback(callback)
      : (callback) => this.#clock.requestAnimationFrame(callback);
    const cancel = native
      ? (id) => source.cancelVideoFrameCallback(id)
      : (id) => this.#clock.cancelAnimationFrame(id);
    let lastPresented = 0;
    const observe = (timestamp, metadata) => {
      if (!this.#active(generation)) return;
      const mediaTime = metadata?.mediaTime ?? source.currentTime;
      const quality = native ? undefined : source.getVideoPlaybackQuality?.();
      const presented = quality ? quality.totalVideoFrames - quality.droppedVideoFrames : 0;
      const fresh =
        native || (presented > 0 ? presented !== lastPresented : mediaTime !== this.#lastMediaTime);
      if (
        fresh &&
        !this.#track.muted &&
        source.readyState >= 2 &&
        source.videoWidth &&
        source.videoHeight
      ) {
        lastPresented = presented;
        this.#lastMediaTime = mediaTime;
        this.#frame(timestamp, mediaTime);
      }
      if (this.#active(generation)) schedule();
    };
    const schedule = () => {
      const id = request(observe);
      this.#cancelFrame = () => cancel(id);
    };
    schedule();
  }

  #frame(timestamp, mediaTime) {
    const { videoWidth: width, videoHeight: height } = this.#source;
    const first = this.#state.status !== "live";
    this.#lastFrame = this.#clock.performance.now();
    this.#sample ??= { started: timestamp, frames: 0 };
    let fps = this.#state.fps;
    const elapsed = timestamp - this.#sample.started;
    if (elapsed >= 1000) {
      fps = Math.round((this.#sample.frames * 1000) / elapsed);
      // A single frame on a failing feed must not replenish the retry budget.
      if (this.#sample.frames >= 3) this.#attempt = 0;
      this.#sample = { started: timestamp, frames: 0 };
    }
    this.#sample.frames += 1;
    if (first) {
      this.#closeGap("resumed");
      this.#holdAwake(this.#generation);
    }
    this.#publish("live", width, height, fps);
    if (!this.#frames.size) return;
    const frame = Object.freeze({ source: this.#source, timestamp, mediaTime, width, height });
    for (const subscriber of this.#frames) {
      if (subscriber.pending || !this.#track) continue;
      try {
        const work = subscriber.listener(frame);
        if (work?.then) {
          subscriber.pending = true;
          Promise.resolve(work)
            .catch(() => console.error("Camera frame consumer failed"))
            .finally(() => {
              subscriber.pending = false;
            });
        }
      } catch {
        console.error("Camera frame consumer failed");
      }
    }
  }

  #interrupt(reason) {
    this.#openGap(reason);
    this.#reset();
    if (this.#attempt >= retryDelays.length) {
      this.#fail("interrupted");
      return;
    }
    this.#publish("recovering");
    this.#retry = this.#clock.setTimeout(() => {
      this.#retry = undefined;
      this.start();
    }, retryDelays[this.#attempt++]);
  }

  #fail(status) {
    this.#wanted = false;
    this.#reset();
    this.#publish(status);
  }

  #openGap(reason) {
    if (this.#gap || this.#state.status !== "live") return;
    this.#gap = Object.freeze({
      id: this.#clock.crypto.randomUUID(),
      reason,
      startedAt: new Date().toISOString(),
    });
    notify(this.#interruptions, this.#gap);
  }

  #closeGap(outcome) {
    if (!this.#gap) return;
    const gap = Object.freeze({ ...this.#gap, endedAt: new Date().toISOString(), outcome });
    this.#gap = null;
    notify(this.#interruptions, gap);
  }

  #holdAwake(generation) {
    if (!this.#navigator.wakeLock?.request || this.#wake || this.#wakeRequest) return;
    this.#wakeRequest = this.#navigator.wakeLock
      .request("screen")
      .then(async (lock) => {
        if (!this.#active(generation)) {
          await lock.release();
          return;
        }
        if (lock.released) return;
        this.#wake = lock;
        lock.addEventListener(
          "release",
          () => {
            if (this.#wake === lock) this.#wake = undefined;
          },
          { once: true },
        );
      })
      .catch(() => {
        // Wake lock may be unavailable or denied by device policy.
      })
      .finally(() => {
        this.#wakeRequest = undefined;
        if (generation !== this.#generation && this.#state.status === "live") {
          this.#holdAwake(this.#generation);
        }
      });
  }

  #reset() {
    this.#generation += 1;
    this.#clock.clearTimeout(this.#retry);
    this.#retry = undefined;
    this.#clock.clearInterval(this.#watchdog);
    this.#cancelFrame?.();
    this.#cancelFrame = undefined;
    this.#unlisten?.();
    this.#unlisten = undefined;
    stopTracks(this.#stream);
    this.#stream = this.#track = undefined;
    if (this.#source.srcObject) {
      this.#source.pause();
      this.#source.srcObject = null;
    }
    this.#releaseLease?.();
    this.#releaseLease = undefined;
    const lock = this.#wake;
    this.#wake = undefined;
    if (lock) void lock.release().catch(() => {});
    this.#sample = this.#lastMediaTime = undefined;
  }
}
