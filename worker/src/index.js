/**
 * Cloudflare Worker fuer K wie Kinderbuch:
 * - POST /telegram : Gefuehrter Telegram-Wizard (inkl. Multi-Clip/Multi-Foto Sammlung) + Freigabe-Buttons
 * - GET/POST /meta : Meta Webhook Verifizierung + Kommentar-zu-DM (TIERE / BERUFE)
 */

const GITHUB_OWNER = "Kwiekinderbuch-svg";
const GITHUB_REPO = "kwiekinderbuch-social-bot";

const BOOK_LINKS = {
  TIERE: "https://www.amazon.de/dp/B0GF2NWJ3S",
  BERUFE: "https://www.amazon.de/dp/B0GW5CTX6R",
  FAHRZEUGE: "https://www.amazon.de/dp/B0HGQF4626",
};

async function tgApi(env, method, payload) {
  const res = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/${method}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return res.json();
}

async function triggerGitHub(env, eventType, clientPayload) {
  const res = await fetch(
    `https://api.github.com/repos/${GITHUB_OWNER}/${GITHUB_REPO}/dispatches`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.GITHUB_PAT}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "kwiekinderbuch-worker",
      },
      body: JSON.stringify({
        event_type: eventType,
        client_payload: clientPayload,
      }),
    }
  );
  return res.ok;
}

function makeDraftId() {
  const now = new Date().toISOString().replace(/[-:TZ.]/g, "").slice(0, 14);
  const rand = Math.random().toString(36).slice(2, 6);
  return `d_${now}_${rand}`;
}

const MAIN_KEYBOARD = {
  keyboard: [
    [{ text: "✨ Neuen Beitrag erstellen" }],
    [{ text: "📱 Instagram Story" }, { text: "🎲 Archiv-Vorschlag" }],
    [{ text: "📊 Letzter Beitrag" }, { text: "❓ Hilfe & Ablauf" }],
  ],
  resize_keyboard: true,
  is_persistent: true,
};

async function sendMainMenu(env, chatId) {
  await tgApi(env, "sendMessage", {
    chat_id: chatId,
    text:
      "👋 *Willkommen bei deinem K-wie-Kinderbuch-Assistenten!*\n\n" +
      "Du musst dir keine Befehle merken — tippe einfach unten auf eine der *großen Tasten*, klicke hier auf einen Button oder sende mir direkt ein *Foto oder Video*:",
    parse_mode: "Markdown",
    reply_markup: {
      inline_keyboard: [
        [{ text: "🎲 Fertigen Beitrag aus Bild-Archiv erstellen", callback_data: "reminder:vorschlag" }],
        [{ text: "📱 Tägliche Instagram Story vorschlagen", callback_data: "menu:story" }],
        [{ text: "📸 Eigene Fotos / Videos senden (So geht's)", callback_data: "menu:upload_hint" }],
        [{ text: "📊 Letzter Beitrag & beste Zeiten", callback_data: "menu:last" }],
        [{ text: "❓ Kurze Schritt-für-Schritt-Anleitung", callback_data: "menu:help" }],
      ],
    },
  });
  await tgApi(env, "sendMessage", {
    chat_id: chatId,
    text: "👇 Über die Schnell-Tasten ganz unten kannst du jederzeit alles mit *1 Klick* starten:",
    parse_mode: "Markdown",
    reply_markup: MAIN_KEYBOARD,
  });
}

async function sendHelp(env, chatId) {
  await tgApi(env, "sendMessage", {
    chat_id: chatId,
    text:
      "📖 *So einfach bedienst du den Bot:*\n\n" +
      "1️⃣ *Material schicken oder Archiv wählen*\n" +
      "• Schicke einfach 1 oder mehrere *Fotos oder Videos* hier in den Chat (du kannst danach optional noch einen kurzen Wunsch-Text schreiben) — *oder* tippe auf *🎲 Archiv-Vorschlag*.\n\n" +
      "2️⃣ *3 kurze Fragen anklicken*\n" +
      "• Format wählen (z. B. Karussell oder Video-Reel)\n" +
      "• Buch wählen (Tiere, Berufe oder beide)\n" +
      "• Thema wählen (Blick ins Buch, 3-Satz-Prinzip, eure Geschichte oder Kaufen)\n\n" +
      "3️⃣ *Vorschau prüfen & freigeben*\n" +
      "• Nach ca. 45–90 Sekunden kommen die fertigen Bilder + Texte zurück.\n" +
      "• Mit *1 Klick* kannst du sofort posten, für *19:45 Uhr* einplanen oder ein neues Design testen.\n\n" +
      "4️⃣ *Automatische Extras*\n" +
      "• *Jeden Morgen 09:30 Uhr:* Neuer Story-Vorschlag zur Prüfung.\n" +
      "• *Dienstag & Sonntag 17:00 Uhr:* Erinnerung mit Tipp, was du als Nächstes posten kannst.\n" +
      "• *Kommentar-Automatik:* Wer *TIERE* oder *BERUFE* kommentiert, bekommt automatisch den Amazon-Link per Instagram-DM.",
    parse_mode: "Markdown",
    reply_markup: MAIN_KEYBOARD,
  });
}

async function sendFormatStep(env, chatId, sess) {
  const hasVideo = (sess.media_types || []).includes("video") || sess.media_type === "video";
  const count = (sess.file_ids || []).length || 1;
  const formatButtons = hasVideo
    ? [
        [{ text: `🎬 Smart-Reel (${count} Video${count > 1 ? "s" : ""} + Musik & Untertitel)`, callback_data: "fmt:reel" }],
        [{ text: "📚 Bilder-Karussell aus Video (+ Pinterest)", callback_data: "fmt:carousel" }],
        [{ text: "❌ Abbrechen", callback_data: "wizard:cancel" }],
      ]
    : [
        [{ text: `📚 Mehrere Bilder zum Wischen (${count} Foto${count > 1 ? "s" : ""} → Karussell)`, callback_data: "fmt:carousel" }],
        [{ text: "🎬 Animiertes Reel mit Musik (+ Pinterest)", callback_data: "fmt:reel" }],
        [{ text: "🖼️ 1 einzelnes Beitrags-Bild (+ Pinterest)", callback_data: "fmt:single" }],
        [{ text: "❌ Abbrechen", callback_data: "wizard:cancel" }],
      ];

  await tgApi(env, "sendMessage", {
    chat_id: chatId,
    text: "Schritt 1 🎨 *Welches Format möchtest du erstellen?*",
    parse_mode: "Markdown",
    reply_markup: { inline_keyboard: formatButtons },
  });
}

async function sendBookStep(env, chatId, sess = {}) {
  const totalSteps = sess.format === "reel" ? 4 : 3;
  await tgApi(env, "sendMessage", {
    chat_id: chatId,
    text: `Schritt 2 von ${totalSteps} 📚 *Welches Buch oder Thema soll im Mittelpunkt stehen?*`,
    parse_mode: "Markdown",
    reply_markup: {
      inline_keyboard: [
        [{ text: "🐾 Band 1: Tiere (11,99 €)", callback_data: "book:tiere" }],
        [{ text: "🚒 Band 2: Berufe (11,99 €)", callback_data: "book:berufe" }],
        [{ text: "🚗 Band 3: Fahrzeuge (11,99 €)", callback_data: "book:fahrzeuge" }],
        [{ text: "📚 Alle Bücher zusammen", callback_data: "book:both" }],
        [{ text: "➕ Neues Thema eintragen (Neuvorstellung)", callback_data: "book:custom" }],
        [
          { text: "⬅️ Zurück", callback_data: "back:fmt" },
          { text: "❌ Abbrechen", callback_data: "wizard:cancel" },
        ],
      ],
    },
  });
}

async function sendFocusStep(env, chatId, sess = {}) {
  const totalSteps = sess.format === "reel" ? 4 : 3;
  await tgApi(env, "sendMessage", {
    chat_id: chatId,
    text: `Schritt 3 von ${totalSteps} 🎯 *Welchen Beitrags-Typ möchtest du erstellen?*`,
    parse_mode: "Markdown",
    reply_markup: {
      inline_keyboard: [
        [{ text: "🌟 Neue Buchvorstellung (neues Design!)", callback_data: "focus:book_launch" }],
        [{ text: "🛠️ Work in Progress (Buch-Entstehung)", callback_data: "focus:wip" }],
        [
          { text: "👨‍🔧 Über Kevin", callback_data: "focus:story_kevin" },
          { text: "👨‍👧 Über Jan", callback_data: "focus:story_jan" },
        ],
        [
          { text: "👀 Blick ins Buch", callback_data: "focus:peek" },
          { text: "✍️ 3-Satz-Prinzip", callback_data: "focus:grammar" },
        ],
        [
          { text: "🎁 Geschenk & Kaufen", callback_data: "focus:buy" },
          { text: "👨‍👦 Kevin & Jan Team", callback_data: "focus:story" },
        ],
        [
          { text: "⬅️ Zurück", callback_data: "back:book" },
          { text: "❌ Abbrechen", callback_data: "wizard:cancel" },
        ],
      ],
    },
  });
}

async function sendMusicStep(env, chatId) {
  await tgApi(env, "sendMessage", {
    chat_id: chatId,
    text: "Schritt 4 von 4 🎵 *Hintergrundmusik für dein Reel:*\n_(Falls gesprochen wird, wird die Musik automatisch leise geduckt und deutsche Untertitel werden eingeblendet!)_",
    parse_mode: "Markdown",
    reply_markup: {
      inline_keyboard: [
        [{ text: "🎵 Mit sanfter Hintergrundmusik (Empfohlen)", callback_data: "music:on" }],
        [{ text: "🔇 Ohne Musik (nur Originalton)", callback_data: "music:off" }],
        [
          { text: "⬅️ Zurück", callback_data: "back:focus" },
          { text: "❌ Abbrechen", callback_data: "wizard:cancel" },
        ],
      ],
    },
  });
}

async function launchRenderDraft(env, chatId, sess) {
  const draftId = makeDraftId();
  sess.draft_id = draftId;
  await env.STATE_KV.put(`draft:${draftId}`, JSON.stringify(sess), { expirationTtl: 604800 });
  await env.STATE_KV.delete(`wizard:${chatId}`);
  const hasVideo = (sess.media_types || []).includes("video") || sess.media_type === "video";
  await tgApi(env, "sendMessage", {
    chat_id: chatId,
    text:
      sess.format === "reel"
        ? hasVideo
          ? "⏳ Alles klar! Dein Video wird jetzt analysiert, professionell geschnitten, mit Untertiteln & Musik versehen und vorbereitet (ca. 60–90 Sekunden)…"
          : "⏳ Alles klar! Ich erstelle jetzt aus deinen Fotos ein animiertes Hochkant-Reel mit sanfter Musik & Design (ca. 45–60 Sekunden)…"
        : "⏳ Alles klar! Ich gestalte jetzt dein neues Design, prüfe alle Texte und schicke dir gleich die Vorschau zur Freigabe (ca. 45–60 Sekunden)…",
    reply_markup: MAIN_KEYBOARD,
  });
  const ok = await triggerGitHub(env, "render_draft", {
    draft_id: draftId,
    chat_id: chatId,
    file_id: (sess.file_ids && sess.file_ids[0]) || sess.file_id || "ARCHIVE",
    file_ids: sess.file_ids || [sess.file_id || "ARCHIVE"],
    format: sess.format || "carousel",
    book_key: sess.book_key || "tiere",
    custom_book: sess.custom_book || "",
    focus: sess.focus || "peek",
    music: sess.music || "on",
    user_note: sess.user_note || "",
  });
  if (!ok) {
    await tgApi(env, "sendMessage", {
      chat_id: chatId,
      text: "❌ Hoppla, der Erstellungs-Auftrag konnte nicht gestartet werden. Bitte gleich noch einmal versuchen.",
    });
  }
}

async function handleTelegram(request, env) {
  const secretHdr = request.headers.get("X-Telegram-Bot-Api-Secret-Token");
  if (env.TELEGRAM_WEBHOOK_SECRET && secretHdr !== env.TELEGRAM_WEBHOOK_SECRET) {
    return new Response("Forbidden", { status: 403 });
  }
  const update = await request.json();
  const allowedId = String(env.TELEGRAM_ALLOWED_USER_ID || "").trim();

  if (update.callback_query) {
    const cq = update.callback_query;
    const fromId = String(cq.from?.id || "");
    if (allowedId && fromId !== allowedId) return new Response("Ignored", { status: 200 });
    const chatId = String(cq.message?.chat?.id || fromId);
    const data = cq.data || "";
    await tgApi(env, "answerCallbackQuery", { callback_query_id: cq.id });

    const sessRaw = await env.STATE_KV.get(`wizard:${chatId}`);
    const sess = sessRaw ? JSON.parse(sessRaw) : {};

    if (data === "wizard:cancel" || data === "collect:clear") {
      await env.STATE_KV.delete(`wizard:${chatId}`);
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text: "🗑️ Alles abgebrochen. Du kannst einfach neu starten, indem du unten eine Taste tippst oder ein Foto/Video schickst.",
        reply_markup: MAIN_KEYBOARD,
      });
      return new Response("OK");
    }

    if (data === "menu:upload_hint") {
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text:
          "📸 *Eigene Fotos oder Videos nutzen:*\n\n" +
          "Tippe unten links auf die *Büroklammer 📎*, wähle *1 oder mehrere Fotos/Videos* aus und schicke sie einfach ab.\n" +
          "Danach fragt dich der Assistent automatisch Schritt für Schritt nach Format, Buch und Thema!",
        parse_mode: "Markdown",
        reply_markup: MAIN_KEYBOARD,
      });
      return new Response("OK");
    }

    if (data === "menu:help") {
      await sendHelp(env, chatId);
      return new Response("OK");
    }

    if (data === "menu:story") {
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text: "⏳ Ich suche ein passendes Bild aus euren Instagram-Beiträgen und erstelle einen neuen Story-Vorschlag (dauert ca. 20–30 Sekunden)…",
        reply_markup: MAIN_KEYBOARD,
      });
      await triggerGitHub(env, "daily_story_draft", { chat_id: chatId });
      return new Response("OK");
    }

    if (data === "menu:last") {
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text: "⏳ Ich schaue kurz nach deinem letzten Beitrag und den besten Zeiten (dauert ca. 20 Sekunden)…",
        reply_markup: MAIN_KEYBOARD,
      });
      await triggerGitHub(env, "post_reminder", { chat_id: chatId });
      return new Response("OK");
    }

    if (data === "reminder:vorschlag") {
      const archSess = { file_ids: ["ARCHIVE"], media_types: ["photo"], user_note: "" };
      await env.STATE_KV.put(`wizard:${chatId}`, JSON.stringify(archSess), { expirationTtl: 86400 });
      await sendFormatStep(env, chatId, archSess);
      return new Response("OK");
    }

    if (data === "collect:go" || data === "back:fmt") {
      sess.collecting = false;
      await env.STATE_KV.put(`wizard:${chatId}`, JSON.stringify(sess), { expirationTtl: 86400 });
      await sendFormatStep(env, chatId, sess);
      return new Response("OK");
    }

    if (data === "back:book") {
      await sendBookStep(env, chatId, sess);
      return new Response("OK");
    }

    if (data === "back:focus") {
      await sendFocusStep(env, chatId, sess);
      return new Response("OK");
    }

    if (data.startsWith("fmt:")) {
      sess.format = data.split(":")[1];
      sess.collecting = false;
      await env.STATE_KV.put(`wizard:${chatId}`, JSON.stringify(sess), { expirationTtl: 86400 });
      await sendBookStep(env, chatId, sess);
      return new Response("OK");
    }

    if (data.startsWith("book:")) {
      const picked = data.split(":")[1];
      if (picked === "custom") {
        sess.book_key = "custom";
        sess.awaiting_custom_book = true;
        await env.STATE_KV.put(`wizard:${chatId}`, JSON.stringify(sess), { expirationTtl: 86400 });
        await tgApi(env, "sendMessage", {
          chat_id: chatId,
          text: "📝 *Neues Buch-Thema eintragen:*\n\nSchreibe jetzt einfach den Namen des neuen Themas hier in den Chat (z. B. *Dinosaurier*, *Bauernhof* oder *Weltall*)!",
          parse_mode: "Markdown",
          reply_markup: {
            inline_keyboard: [
              [
                { text: "⬅️ Zurück", callback_data: "back:book" },
                { text: "❌ Abbrechen", callback_data: "wizard:cancel" },
              ],
            ],
          },
        });
        return new Response("OK");
      }
      sess.book_key = picked;
      sess.custom_book = "";
      sess.awaiting_custom_book = false;
      await env.STATE_KV.put(`wizard:${chatId}`, JSON.stringify(sess), { expirationTtl: 86400 });
      await sendFocusStep(env, chatId, sess);
      return new Response("OK");
    }

    if (data.startsWith("focus:")) {
      sess.focus = data.split(":")[1];
      await env.STATE_KV.put(`wizard:${chatId}`, JSON.stringify(sess), { expirationTtl: 86400 });
      if (sess.format === "reel") {
        await sendMusicStep(env, chatId);
      } else {
        await launchRenderDraft(env, chatId, sess);
      }
      return new Response("OK");
    }

    if (data.startsWith("music:")) {
      sess.music = data.split(":")[1];
      await launchRenderDraft(env, chatId, sess);
      return new Response("OK");
    }

    if (data.startsWith("pub_now:")) {
      const [, draftId, platforms] = data.split(":");
      const platLabel =
        platforms === "all" ? "Instagram + Facebook + Pinterest"
        : platforms === "ig_fb" ? "Instagram + Facebook"
        : platforms === "fb" ? "Facebook"
        : platforms === "both" ? "Instagram + Pinterest"
        : platforms === "ig_trial" ? "Instagram als Test-Reel (Trial)"
        : platforms === "ig" ? "Instagram"
        : "Pinterest";
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text: `🚀 Alles klar! Dein Beitrag wird jetzt auf *${platLabel}* veröffentlicht (Bestätigung folgt gleich)…`,
        parse_mode: "Markdown",
        reply_markup: MAIN_KEYBOARD,
      });
      await triggerGitHub(env, "publish_draft", { draft_id: draftId, platforms });
      return new Response("OK");
    }

    if (data.startsWith("pub_slot:")) {
      const draftId = data.split(":")[1];
      await triggerGitHub(env, "schedule_draft", { draft_id: draftId, chat_id: chatId });
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text: "📅 Perfekt! Dein Beitrag ist eingeplant und erscheint automatisch um *19:45 Uhr MEZ*!",
        parse_mode: "Markdown",
        reply_markup: MAIN_KEYBOARD,
      });
      return new Response("OK");
    }

    if (data.startsWith("regen:")) {
      const oldDraftId = data.split(":")[1];
      const oldRaw = await env.STATE_KV.get(`draft:${oldDraftId}`);
      if (!oldRaw) {
        await tgApi(env, "sendMessage", {
          chat_id: chatId,
          text: "⚠️ Dieser Entwurf ist älter als 7 Tage. Bitte starte einfach einen neuen Beitrag.",
          reply_markup: MAIN_KEYBOARD,
        });
        return new Response("OK");
      }
      const old = JSON.parse(oldRaw);
      const newDraftId = makeDraftId();
      old.draft_id = newDraftId;
      await env.STATE_KV.put(`draft:${newDraftId}`, JSON.stringify(old), { expirationTtl: 604800 });
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text: "🔄 Alles klar! Ich erstelle eine neue Variante mit einem frischen Design…",
      });
      await triggerGitHub(env, "render_draft", {
        draft_id: newDraftId,
        chat_id: chatId,
        file_id: (old.file_ids && old.file_ids[0]) || old.file_id || "ARCHIVE",
        file_ids: old.file_ids || [old.file_id || "ARCHIVE"],
        format: old.format || "carousel",
        book_key: old.book_key || "tiere",
        custom_book: old.custom_book || "",
        focus: old.focus || "peek",
        music: old.music || "on",
        user_note: old.user_note || "",
      });
      return new Response("OK");
    }

    if (data.startsWith("story_pub:")) {
      const storyId = data.split(":")[1];
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text: "🚀 Alles klar! Deine Story wird jetzt hochgeladen (Bestätigung folgt gleich)…",
        reply_markup: MAIN_KEYBOARD,
      });
      await triggerGitHub(env, "publish_story", { story_id: storyId });
      return new Response("OK");
    }

    if (data === "story_regen") {
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text: "🔄 Ich suche ein anderes Foto aus euren Beiträgen und bastle eine neue Story…",
      });
      await triggerGitHub(env, "daily_story_draft", { chat_id: chatId });
      return new Response("OK");
    }

    if (data.startsWith("reject:")) {
      const draftId = data.split(":")[1];
      await env.STATE_KV.delete(`draft:${draftId}`);
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text: "❌ Verworfen. Unten kannst du jederzeit etwas Neues starten!",
        reply_markup: MAIN_KEYBOARD,
      });
      return new Response("OK");
    }
    return new Response("OK");
  }

  const msg = update.message;
  if (!msg) return new Response("OK");
  const fromId = String(msg.from?.id || "");
  if (allowedId && fromId !== allowedId) return new Response("Ignored", { status: 200 });
  const chatId = String(msg.chat.id);
  const text = (msg.text || msg.caption || "").trim();
  const cmd = text.split("@")[0].toLowerCase();

  let fileId = null;
  let mediaType = null;
  if (msg.photo && msg.photo.length > 0) {
    fileId = msg.photo[msg.photo.length - 1].file_id;
    mediaType = "photo";
  } else if (msg.video) {
    fileId = msg.video.file_id;
    mediaType = "video";
  } else if (msg.document) {
    const mime = msg.document.mime_type || "";
    if (mime.startsWith("image/")) {
      fileId = msg.document.file_id;
      mediaType = "photo";
    } else if (mime.startsWith("video/")) {
      fileId = msg.document.file_id;
      mediaType = "video";
    }
  } else if (cmd === "/start" || cmd === "/menu") {
    await sendMainMenu(env, chatId);
    return new Response("OK");
  } else if (cmd === "/hilfe" || text === "❓ Hilfe & Ablauf") {
    await sendHelp(env, chatId);
    return new Response("OK");
  } else if (cmd === "/abbrechen") {
    await env.STATE_KV.delete(`wizard:${chatId}`);
    await tgApi(env, "sendMessage", {
      chat_id: chatId,
      text: "🗑️ Aktueller Vorgang abgebrochen.",
      reply_markup: MAIN_KEYBOARD,
    });
    return new Response("OK");
  } else if (cmd === "/beitrag" || text === "✨ Neuen Beitrag erstellen") {
    await tgApi(env, "sendMessage", {
      chat_id: chatId,
      text: "✨ *Neuen Beitrag erstellen* — wie möchtest du starten?",
      parse_mode: "Markdown",
      reply_markup: {
        inline_keyboard: [
          [{ text: "🎲 Fertigen Vorschlag aus Bild-Archiv nutzen", callback_data: "reminder:vorschlag" }],
          [{ text: "📸 Eigene Fotos / Videos senden (Anleitung)", callback_data: "menu:upload_hint" }],
        ],
      },
    });
    return new Response("OK");
  } else if (cmd === "/vorschlag" || text === "🎲 Archiv-Vorschlag") {
    fileId = "ARCHIVE";
    mediaType = "photo";
  } else if (cmd === "/story" || text === "📱 Instagram Story") {
    await tgApi(env, "sendMessage", {
      chat_id: chatId,
      text: "⏳ Ich erstelle dir einen neuen Story-Vorschlag aus euren bisherigen Instagram-Beiträgen (ca. 20–30 Sekunden)…",
      reply_markup: MAIN_KEYBOARD,
    });
    await triggerGitHub(env, "daily_story_draft", { chat_id: chatId });
    return new Response("OK");
  } else if (cmd === "/letzter" || text === "📊 Letzter Beitrag") {
    await tgApi(env, "sendMessage", {
      chat_id: chatId,
      text: "⏳ Ich lade deinen letzten Beitrag und den aktuellen Abwechslungs-Tipp (ca. 20 Sekunden)…",
      reply_markup: MAIN_KEYBOARD,
    });
    await triggerGitHub(env, "post_reminder", { chat_id: chatId });
    return new Response("OK");
  }

  if (!fileId) {
    const activeRaw = await env.STATE_KV.get(`wizard:${chatId}`);
    const active = activeRaw ? JSON.parse(activeRaw) : null;
    if (active && active.awaiting_custom_book === true && text) {
      const cleanTopic = text.replace(/[*_`[\]]/g, "").trim();
      active.book_key = "custom";
      active.custom_book = cleanTopic;
      active.awaiting_custom_book = false;
      await env.STATE_KV.put(`wizard:${chatId}`, JSON.stringify(active), { expirationTtl: 86400 });
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text: `✅ Alles klar! Neues Thema eingetragen: *${cleanTopic}*`,
        parse_mode: "Markdown",
      });
      await sendFocusStep(env, chatId, active);
      return new Response("OK");
    }
    if (active && active.collecting === true && Array.isArray(active.file_ids) && text) {
      active.user_note = [active.user_note, text].filter(Boolean).join(" | ");
      await env.STATE_KV.put(`wizard:${chatId}`, JSON.stringify(active), { expirationTtl: 86400 });
      const n = active.file_ids.length;
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text: `📝 *Text-Wunsch gespeichert:* „${text.replace(/[*_`[\]]/g, "")}“\nDu kannst noch mehr Fotos/Videos schicken oder jetzt fortfahren:`,
        parse_mode: "Markdown",
        reply_markup: {
          inline_keyboard: [
            [{ text: `✅ Weiter mit ${n} Datei${n > 1 ? "en" : ""} →`, callback_data: "collect:go" }],
            [{ text: "🗑️ Verwerfen", callback_data: "collect:clear" }],
          ],
        },
      });
      return new Response("OK");
    }

    await sendMainMenu(env, chatId);
    return new Response("OK");
  }

  if (fileId === "ARCHIVE") {
    const sess = { file_ids: ["ARCHIVE"], media_types: ["photo"], user_note: "" };
    await env.STATE_KV.put(`wizard:${chatId}`, JSON.stringify(sess), { expirationTtl: 86400 });
    await sendFormatStep(env, chatId, sess);
    return new Response("OK");
  }

  // Mehrere Fotos/Videos einsammeln oder direkt weitergehen
  const prevRaw = await env.STATE_KV.get(`wizard:${chatId}`);
  const prev = prevRaw ? JSON.parse(prevRaw) : null;
  const isAdding = prev && prev.collecting === true && Array.isArray(prev.file_ids);

  const sess = isAdding
    ? {
        file_ids: [...prev.file_ids, fileId],
        media_types: [...(prev.media_types || []), mediaType],
        user_note: [prev.user_note, text].filter(Boolean).join(" | "),
        collecting: true,
      }
    : {
        file_ids: [fileId],
        media_types: [mediaType],
        user_note: text,
        collecting: true,
      };

  await env.STATE_KV.put(`wizard:${chatId}`, JSON.stringify(sess), { expirationTtl: 86400 });
  const n = sess.file_ids.length;
  await tgApi(env, "sendMessage", {
    chat_id: chatId,
    text:
      `📥 *${mediaType === "video" ? "Video" : "Foto"} #${n} gespeichert!*\n\n` +
      `Möchtest du noch *weitere Fotos/Videos* schicken (oder einen kurzen Wunschtext eintippen)?\n` +
      `Sonst tippe einfach direkt auf *Weiter*:`,
    parse_mode: "Markdown",
    reply_markup: {
      inline_keyboard: [
        [{ text: `✅ Weiter mit ${n} Datei${n > 1 ? "en" : ""} →`, callback_data: "collect:go" }],
        [{ text: "🗑️ Verwerfen & abbrechen", callback_data: "collect:clear" }],
      ],
    },
  });
  return new Response("OK");
}

function matchBookKeyword(rawText) {
  const text = (rawText || "").toUpperCase();
  if (/\bTIERE\b/.test(text)) return "TIERE";
  if (/\bBERUFE\b/.test(text)) return "BERUFE";
  if (/\bFAHRZEUGE\b/.test(text)) return "FAHRZEUGE";
  return null;
}

function buildDmText(matchedBook) {
  const link = BOOK_LINKS[matchedBook];
  if (matchedBook === "TIERE") {
    return `Hallo! 🐾 Schön, dass dir unser Tier-ABC gefällt! Hier ist der direkte Amazon-Link zu „K wie Kinderbuch: Tiere“ (11,99 €): ${link} 📚✨`;
  }
  if (matchedBook === "BERUFE") {
    return `Hallo! 🚒 Schön, dass dir unser Berufe-ABC gefällt! Hier ist der direkte Amazon-Link zu „K wie Kinderbuch: Berufe“ (11,99 €): ${link} 📚✨`;
  }
  return `Hallo! 🚗 Schön, dass dir unser Fahrzeuge-ABC gefällt! Hier ist der direkte Amazon-Link zu „K wie Kinderbuch: Fahrzeuge“ (11,99 €): ${link} 📚✨`;
}

async function sendIgReply(env, recipientObj, msgText) {
  if (!env.META_ACCESS_TOKEN || !env.META_IG_USER_ID) {
    return { ok: false, status: 0, body: "Missing META_ACCESS_TOKEN or META_IG_USER_ID" };
  }
  const endpoints = [
    `https://graph.facebook.com/v21.0/${env.META_IG_USER_ID}/messages`,
    ...(env.META_PAGE_ID ? [`https://graph.facebook.com/v21.0/${env.META_PAGE_ID}/messages`] : []),
  ];
  let lastResult = null;
  for (const base of endpoints) {
    const res = await fetch(`${base}?access_token=${encodeURIComponent(env.META_ACCESS_TOKEN)}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ recipient: recipientObj, message: { text: msgText } }),
    });
    const bodyText = await res.text();
    lastResult = { ok: res.ok, status: res.status, endpoint: base, body: bodyText.slice(0, 400) };
    if (res.ok) return lastResult;
  }
  return lastResult;
}

async function handleMetaWebhook(request, env) {
  const url = new URL(request.url);
  if (request.method === "GET") {
    const mode = url.searchParams.get("hub.mode");
    const token = url.searchParams.get("hub.verify_token");
    const challenge = url.searchParams.get("hub.challenge");
    if (mode === "subscribe" && token && token === env.META_VERIFY_TOKEN) {
      return new Response(challenge || "", { status: 200 });
    }
    return new Response("Forbidden", { status: 403 });
  }
  const body = await request.json();
  const debugLog = {
    ts: new Date().toISOString(),
    object: body.object || "",
    events: [],
  };

  if (body.object !== "instagram") {
    await env.STATE_KV.put("meta_last_debug", JSON.stringify(debugLog), { expirationTtl: 604800 });
    return new Response("OK");
  }

  for (const entry of body.entry || []) {
    // 1. Kommentare (entry[].changes[] mit field === "comments")
    for (const ch of entry.changes || []) {
      if (ch.field === "comments") {
        const v = ch.value || {};
        const commentId = v.id;
        const matchedBook = matchBookKeyword(v.text);
        const isSelf = v.from?.id && String(v.from.id) === String(env.META_IG_USER_ID);
        if (!commentId || isSelf || !matchedBook) {
          debugLog.events.push({ type: "comment_skip", commentId, isSelf, matchedBook });
          continue;
        }
        const dedupKey = `dm_sent:c:${commentId}`;
        if (await env.STATE_KV.get(dedupKey)) continue;
        await env.STATE_KV.put(dedupKey, "1", { expirationTtl: 2592000 });
        const apiRes = await sendIgReply(env, { comment_id: commentId }, buildDmText(matchedBook));
        debugLog.events.push({ type: "comment_dm", commentId, matchedBook, apiRes });
      } else if (ch.field === "messages") {
        const v = ch.value || {};
        const msgId = v.message?.mid;
        const senderId = v.sender?.id;
        const isEcho = Boolean(v.message?.is_echo);
        const matchedBook = matchBookKeyword(v.message?.text);
        const isSelf = senderId && String(senderId) === String(env.META_IG_USER_ID);
        if (!senderId || isEcho || isSelf || !matchedBook) {
          debugLog.events.push({ type: "change_msg_skip", isEcho, isSelf, matchedBook });
          continue;
        }
        const dedupKey = `dm_sent:m:${msgId || `${senderId}:${matchedBook}`}`;
        if (await env.STATE_KV.get(dedupKey)) continue;
        await env.STATE_KV.put(dedupKey, "1", { expirationTtl: 3600 });
        const apiRes = await sendIgReply(env, { id: senderId }, buildDmText(matchedBook));
        debugLog.events.push({ type: "change_msg_dm", matchedBook, apiRes });
      }
    }

    // 2. Direktnachrichten (entry[].messaging[])
    for (const m of entry.messaging || []) {
      const msgId = m.message?.mid;
      const senderId = m.sender?.id;
      const isEcho = Boolean(m.message?.is_echo);
      const matchedBook = matchBookKeyword(m.message?.text);
      const isSelf = senderId && String(senderId) === String(env.META_IG_USER_ID);
      if (!senderId || isEcho || isSelf || !matchedBook) {
        debugLog.events.push({ type: "messaging_skip", isEcho, isSelf, matchedBook });
        continue;
      }
      const dedupKey = `dm_sent:m:${msgId || `${senderId}:${matchedBook}`}`;
      if (await env.STATE_KV.get(dedupKey)) continue;
      await env.STATE_KV.put(dedupKey, "1", { expirationTtl: 3600 });
      const apiRes = await sendIgReply(env, { id: senderId }, buildDmText(matchedBook));
      debugLog.events.push({ type: "messaging_dm", matchedBook, apiRes });
    }
  }

  await env.STATE_KV.put("meta_last_debug", JSON.stringify(debugLog), { expirationTtl: 604800 });
  return new Response("OK");
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/telegram" && request.method === "POST") return handleTelegram(request, env);
    if (url.pathname === "/meta") return handleMetaWebhook(request, env);
    return new Response("K wie Kinderbuch Social Worker is running.", { status: 200 });
  },
};
