import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { CameraEngine } from "../../../wavecounter/web/assets/js/camera.js";

class Track extends EventTarget {
  readyState = "live";
  muted = false;
  stop = vi.fn(() => {
    this.readyState = "ended";
  });

  end() {
    this.readyState = "ended";
    this.dispatchEvent(new Event("ended"));
  }
}

function capture() {
  const track = new Track();
  return {
    track,
    getTracks: () => [track],
    getVideoTracks: () => [track],
    getAudioTracks: () => [],
  };
}

function deferred() {
  let resolve;
  const promise = new Promise((done) => {
    resolve = done;
  });
  return { promise, resolve };
}

function fixture({ native = true, locks } = {}) {
  const callbacks = new Map();
  let id = 0;
  const schedule = (callback) => {
    callbacks.set(++id, callback);
    return id;
  };
  const cancel = (key) => callbacks.delete(key);
  const clock = {
    performance,
    crypto,
    setTimeout,
    clearTimeout,
    setInterval,
    clearInterval,
    requestAnimationFrame: schedule,
    cancelAnimationFrame: cancel,
  };
  const video = {
    srcObject: null,
    videoWidth: 960,
    videoHeight: 540,
    readyState: 2,
    currentTime: 0,
    play: vi.fn(async () => {}),
    pause: vi.fn(),
    requestVideoFrameCallback: native ? schedule : undefined,
    cancelVideoFrameCallback: cancel,
  };
  const getUserMedia = vi.fn(async () => capture());
  const release = vi.fn(async () => {});
  const wakeLock = { request: vi.fn(async () => Object.assign(new EventTarget(), { release })) };
  const engine = new CameraEngine(
    video,
    { mediaDevices: { getUserMedia }, wakeLock, locks },
    clock,
  );
  async function frame(currentTime, advance = 34) {
    await vi.advanceTimersByTimeAsync(advance);
    video.currentTime = currentTime;
    for (const [key, callback] of [...callbacks]) {
      callbacks.delete(key);
      callback(performance.now(), native ? { mediaTime: currentTime } : undefined);
    }
  }
  return { engine, getUserMedia, wakeLock, release, video, frame, callbacks };
}

beforeEach(() => {
  vi.useFakeTimers({
    toFake: ["setTimeout", "clearTimeout", "setInterval", "clearInterval", "performance"],
  });
});
afterEach(() => vi.useRealTimers());

test("serializes permission and retires a late grant before restarting", async () => {
  const { engine, getUserMedia, video, frame, callbacks } = fixture();
  const late = deferred();
  const first = capture();
  const second = capture();
  getUserMedia.mockReturnValueOnce(late.promise).mockResolvedValueOnce(second);
  const pending = engine.start();
  expect(engine.start()).toBe(pending);
  await vi.advanceTimersByTimeAsync(0);
  engine.stop();
  engine.start();
  expect(getUserMedia).toHaveBeenCalledTimes(1);
  late.resolve(first);
  await pending;
  await vi.advanceTimersByTimeAsync(0);
  expect(first.track.stop).toHaveBeenCalledOnce();
  expect(getUserMedia).toHaveBeenCalledTimes(2);
  await frame(0.1);
  expect(engine.videoTrack).toBe(second.track);
  expect(video.srcObject).toBe(second);
  engine.stop();
  expect(second.track.stop).toHaveBeenCalledOnce();
  expect(video.srcObject).toBeNull();
  expect(callbacks.size).toBe(0);
  expect(vi.getTimerCount()).toBe(0);
});

test("negotiates front-facing video only and reports actual frames to independent consumers", async () => {
  const { engine, getUserMedia, frame, wakeLock, release } = fixture();
  getUserMedia.mockRejectedValueOnce({ name: "OverconstrainedError" });
  const work = deferred();
  const slow = vi.fn(() => work.promise);
  const fast = vi.fn();
  engine.subscribeFrames(slow);
  const unsubscribe = engine.subscribeFrames(fast);
  await engine.start();
  expect(getUserMedia).toHaveBeenNthCalledWith(1, {
    audio: false,
    video: {
      facingMode: { ideal: "user" },
      width: { ideal: 1280 },
      height: { ideal: 720 },
      frameRate: { ideal: 30, max: 30 },
    },
  });
  expect(getUserMedia).toHaveBeenNthCalledWith(2, {
    audio: false,
    video: { facingMode: { ideal: "user" } },
  });
  for (let index = 0; index < 32; index++) await frame(index / 30);
  expect(fast).toHaveBeenCalledTimes(32);
  expect(slow).toHaveBeenCalledOnce();
  expect(fast.mock.calls.at(-1)[0]).toMatchObject({ width: 960, height: 540, mediaTime: 31 / 30 });
  expect(engine.state).toEqual({ status: "live", width: 960, height: 540, fps: 29 });
  expect(wakeLock.request).toHaveBeenCalledWith("screen");
  unsubscribe();
  work.resolve();
  await frame(32 / 30);
  expect(slow).toHaveBeenCalledTimes(2);
  expect(fast).toHaveBeenCalledTimes(32);
  engine.stop();
  expect(release).toHaveBeenCalledOnce();
});

test("permission denial and missing devices wait for an explicit retry", async () => {
  const { engine, getUserMedia, frame } = fixture();
  getUserMedia
    .mockRejectedValueOnce({ name: "NotAllowedError" })
    .mockRejectedValueOnce({ name: "NotFoundError" });
  await engine.start();
  expect(engine.state.status).toBe("permission");
  await vi.advanceTimersByTimeAsync(20000);
  expect(getUserMedia).toHaveBeenCalledTimes(1);
  await engine.restart();
  expect(engine.state.status).toBe("unavailable");
  await engine.restart();
  await frame(0.1);
  expect(engine.state.status).toBe("live");
  engine.stop();
});

test("reports one gap for track loss, retries twice, and closes on fresh frames", async () => {
  const { engine, getUserMedia, frame, release } = fixture();
  const interruptions = vi.fn();
  engine.subscribeInterruptions(interruptions);
  await engine.start();
  await frame(0.1);
  getUserMedia.mockRejectedValueOnce({ name: "NotReadableError" });
  engine.videoTrack.end();
  expect(engine.state.status).toBe("recovering");
  expect(release).toHaveBeenCalledOnce();
  await vi.advanceTimersByTimeAsync(2000);
  expect(getUserMedia).toHaveBeenCalledTimes(3);
  expect(interruptions).toHaveBeenCalledOnce();
  await frame(0.2);
  expect(interruptions).toHaveBeenCalledTimes(2);
  expect(interruptions.mock.calls[1][0]).toMatchObject({
    id: interruptions.mock.calls[0][0].id,
    reason: "trackEnded",
    outcome: "resumed",
  });
  engine.stop();
});

test("bounds stale feed recovery and frees resources on stop", async () => {
  const { engine, getUserMedia, frame, video, callbacks } = fixture();
  await engine.start();
  await frame(0.1);
  await vi.advanceTimersByTimeAsync(20000);
  expect(getUserMedia).toHaveBeenCalledTimes(3);
  expect(engine.state.status).toBe("interrupted");
  expect(video.srcObject).toBeNull();
  expect(callbacks.size).toBe(0);
  expect(vi.getTimerCount()).toBe(0);
  engine.stop();
});

test("pauses on suspension, releases a late wake lock and recovers after resume", async () => {
  const { engine, getUserMedia, wakeLock, frame, video } = fixture();
  const wake = deferred();
  const release = vi.fn(async () => {});
  wakeLock.request.mockReturnValueOnce(wake.promise);
  await engine.start();
  await frame(0.1);
  const track = engine.videoTrack;
  engine.suspend("pageHidden");
  expect(engine.state.status).toBe("paused");
  expect(track.stop).toHaveBeenCalledOnce();
  expect(video.srcObject).toBeNull();
  wake.resolve(Object.assign(new EventTarget(), { release }));
  await vi.advanceTimersByTimeAsync(0);
  expect(release).toHaveBeenCalledOnce();
  expect(getUserMedia).toHaveBeenCalledTimes(1);
  engine.resume();
  await vi.advanceTimersByTimeAsync(0);
  await frame(0.1);
  expect(engine.state.status).toBe("live");
  expect(wakeLock.request).toHaveBeenCalledTimes(2);
  engine.stop();
});

test("fallback animation callbacks emit only advancing frames", async () => {
  const { engine, frame } = fixture({ native: false });
  const listen = vi.fn();
  engine.subscribeFrames(listen);
  await engine.start();
  await frame(0.1);
  await frame(0.1);
  await frame(0.2);
  expect(listen.mock.calls.map(([info]) => info.mediaTime)).toEqual([0.1, 0.2]);
  engine.stop();
});

test("another kiosk cannot open the camera until its current owner releases the origin lock", async () => {
  let held = false;
  const locks = {
    async request(_name, _options, callback) {
      if (held) return callback(null);
      held = true;
      try {
        return await callback({});
      } finally {
        held = false;
      }
    },
  };
  const first = fixture({ locks });
  const second = fixture({ locks });
  await first.engine.start();
  await second.engine.start();
  expect(second.engine.state.status).toBe("inUse");
  expect(second.getUserMedia).not.toHaveBeenCalled();
  first.engine.stop();
  await vi.advanceTimersByTimeAsync(0);
  await second.engine.restart();
  await second.frame(0.1);
  expect(second.engine.state.status).toBe("live");
  second.engine.stop();
});
