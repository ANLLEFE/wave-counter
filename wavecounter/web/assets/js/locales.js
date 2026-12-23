const messages = {
  en: {
    skip: "Skip to content",
    language: "Language",
    title: "Workspace overview",
    intro: "Check the connection and availability of WaveCounter services.",
    connection: "Service connection",
    check: "Check connection",
    availability: "Workspace availability",
    counting: "People counting",
    recording: "Video recording",
    unavailable: "Unavailable",
    loginLink: "Staff sign-in",
    kioskLink: "Tablet enrollment",
    status: {
      loading: ["Checking connection…", "Waiting for the service to respond."],
      connected: ["Connected", "WaveCounter responded to the last health check."],
      offline: ["Offline", "Reconnect this device to the network, then check again."],
      unavailable: ["Service unavailable", "Check that WaveCounter is running, then try again."],
      error: [
        "Could not verify connection",
        "Check the network or try the connection check again.",
      ],
    },
  },
  tr: {
    skip: "İçeriğe geç",
    language: "Dil",
    title: "Çalışma alanı",
    intro: "WaveCounter hizmetlerinin bağlantı ve kullanım durumunu kontrol edin.",
    connection: "Hizmet bağlantısı",
    check: "Bağlantıyı kontrol et",
    availability: "Hizmet durumu",
    counting: "Kişi sayımı",
    recording: "Video kaydı",
    unavailable: "Kullanılamıyor",
    loginLink: "Personel girişi",
    kioskLink: "Tablet kaydı",
    status: {
      loading: ["Bağlantı kontrol ediliyor…", "Hizmetin yanıt vermesi bekleniyor."],
      connected: ["Bağlı", "WaveCounter son bağlantı kontrolüne yanıt verdi."],
      offline: ["Çevrimdışı", "Bu cihazı ağa yeniden bağlayın ve tekrar kontrol edin."],
      unavailable: [
        "Hizmet kullanılamıyor",
        "WaveCounter’ın çalıştığını doğrulayın ve tekrar deneyin.",
      ],
      error: ["Bağlantı doğrulanamadı", "Ağ bağlantısını kontrol edin veya tekrar deneyin."],
    },
  },
};

export function getMessages(locale) {
  return locale === "tr" ? messages.tr : messages.en;
}
