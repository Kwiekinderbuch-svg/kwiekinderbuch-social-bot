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

async function sendFormatStep(env, chatId, sess) {
  const hasVideo = (sess.media_types || []).includes("video") || sess.media_type === "video";
  const count = (sess.file_ids || []).length || 1;
  const formatButtons = hasVideo
    ? [
        [{ text: `🎬 Smart-Reel schneiden (${count} Clip${count > 1 ? "s" : ""}) + Pin`, callback_data: "fmt:reel" }],
        [{ text: "📚 Karussell aus Video-Frame + Pin", callback_data: "fmt:carousel" }],
      ]
    : [
        [{ text: `📚 Karussell (${count} Foto${count > 1 ? "s" : ""} → 4 Slides + Pin)`, callback_data: "fmt:carousel" }],
        [{ text: "🖼️ Einzelbild (4:5 + Pin)", callback_data: "fmt:single" }],
      ];

  await tgApi(env, "sendMessage", {
    chat_id: chatId,
    text: "1/3 🎨 *Was soll aus deinem Material erstellt werden?*",
    parse_mode: "Markdown",
    reply_markup: { inline_keyboard: formatButtons },
  });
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

    if (data === "reminder:vorschlag") {
      const archSess = { file_ids: ["ARCHIVE"], media_types: ["photo"], user_note: "" };
      await env.STATE_KV.put(`wizard:${chatId}`, JSON.stringify(archSess), { expirationTtl: 86400 });
      await sendFormatStep(env, chatId, archSess);
      return new Response("OK");
    }

    if (data === "collect:go") {
      sess.collecting = false;
      await env.STATE_KV.put(`wizard:${chatId}`, JSON.stringify(sess), { expirationTtl: 86400 });
      await sendFormatStep(env, chatId, sess);
      return new Response("OK");
    }

    if (data === "collect:clear") {
      await env.STATE_KV.delete(`wizard:${chatId}`);
      await tgApi(env, "sendMessage", { chat_id: chatId, text: "🗑️ Auswahl geleert. Sende einfach ein neues Foto oder Video." });
      return new Response("OK");
    }

    if (data.startsWith("fmt:")) {
      sess.format = data.split(":")[1];
      sess.collecting = false;
      await env.STATE_KV.put(`wizard:${chatId}`, JSON.stringify(sess), { expirationTtl: 86400 });
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text: "2/3 📚 *Welches Buch soll beworben werden?*",
        parse_mode: "Markdown",
        reply_markup: {
          inline_keyboard: [
            [{ text: "🐾 Band 1: Tiere (11,99 €)", callback_data: "book:tiere" }],
            [{ text: "🚒 Band 2: Berufe (11,99 €)", callback_data: "book:berufe" }],
            [{ text: "📚 Beide / Reihe allgemein", callback_data: "book:both" }],
          ],
        },
      });
      return new Response("OK");
    }

    if (data.startsWith("book:")) {
      sess.book_key = data.split(":")[1];
      await env.STATE_KV.put(`wizard:${chatId}`, JSON.stringify(sess), { expirationTtl: 86400 });
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text: "3/3 🎯 *Welcher Themen-Fokus passt am besten?*",
        parse_mode: "Markdown",
        reply_markup: {
          inline_keyboard: [
            [{ text: "👀 Blick ins Buch & Mitmach-Frage", callback_data: "focus:peek" }],
            [{ text: "✍️ 3-Satz-Prinzip & Grammatik", callback_data: "focus:grammar" }],
            [{ text: "👨‍👦 Über Kevin & Jan / Story", callback_data: "focus:story" }],
            [{ text: "🛒 Kauf-Impuls / Geschenkidee", callback_data: "focus:buy" }],
          ],
        },
      });
      return new Response("OK");
    }

    if (data.startsWith("focus:")) {
      sess.focus = data.split(":")[1];
      const draftId = makeDraftId();
      sess.draft_id = draftId;
      await env.STATE_KV.put(`draft:${draftId}`, JSON.stringify(sess), { expirationTtl: 604800 });
      await env.STATE_KV.delete(`wizard:${chatId}`);
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text:
          sess.format === "reel"
            ? "⏳ Alles klar! Gemini analysiert jetzt dein(e) Video(s) Sekunde für Sekunde, schneidet die besten Szenen zusammen und erstellt dein Reel + Pinterest-Pin…"
            : "⏳ Alles klar! Ich prüfe dein Material, wähle ein frisches Flyer-Layout und schicke dir gleich die Vorschau…",
      });
      const ok = await triggerGitHub(env, "render_draft", {
        draft_id: draftId,
        chat_id: chatId,
        file_id: (sess.file_ids && sess.file_ids[0]) || sess.file_id || "ARCHIVE",
        file_ids: sess.file_ids || [sess.file_id || "ARCHIVE"],
        format: sess.format || "carousel",
        book_key: sess.book_key || "tiere",
        focus: sess.focus || "peek",
        user_note: sess.user_note || "",
      });
      if (!ok) {
        await tgApi(env, "sendMessage", {
          chat_id: chatId,
          text: "❌ Konnte den GitHub-Render-Workflow nicht starten (GITHUB_PAT prüfen).",
        });
      }
      return new Response("OK");
    }

    if (data.startsWith("pub_now:")) {
      const [, draftId, platforms] = data.split(":");
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text: `🚀 Starte Veröffentlichung (${platforms}) für \`${draftId}\`…`,
        parse_mode: "Markdown",
      });
      await triggerGitHub(env, "publish_draft", { draft_id: draftId, platforms });
      return new Response("OK");
    }

    if (data.startsWith("pub_slot:")) {
      const draftId = data.split(":")[1];
      await triggerGitHub(env, "schedule_draft", { draft_id: draftId, chat_id: chatId });
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text: `📅 Entwurf \`${draftId}\` ist für den nächsten Abend-Slot (19:00 Uhr) eingeplant!`,
        parse_mode: "Markdown",
      });
      return new Response("OK");
    }

    if (data.startsWith("regen:")) {
      const oldDraftId = data.split(":")[1];
      const oldRaw = await env.STATE_KV.get(`draft:${oldDraftId}`);
      if (!oldRaw) {
        await tgApi(env, "sendMessage", { chat_id: chatId, text: "⚠️ Entwurfs-Sitzung abgelaufen. Bitte Bild/Video erneut senden." });
        return new Response("OK");
      }
      const old = JSON.parse(oldRaw);
      const newDraftId = makeDraftId();
      old.draft_id = newDraftId;
      await env.STATE_KV.put(`draft:${newDraftId}`, JSON.stringify(old), { expirationTtl: 604800 });
      await tgApi(env, "sendMessage", { chat_id: chatId, text: "🔄 Erstelle eine frische Variante mit neuem Layout…" });
      await triggerGitHub(env, "render_draft", {
        draft_id: newDraftId,
        chat_id: chatId,
        file_id: (old.file_ids && old.file_ids[0]) || old.file_id || "ARCHIVE",
        file_ids: old.file_ids || [old.file_id || "ARCHIVE"],
        format: old.format || "carousel",
        book_key: old.book_key || "tiere",
        focus: old.focus || "peek",
        user_note: old.user_note || "",
      });
      return new Response("OK");
    }

    if (data.startsWith("story_pub:")) {
      const storyId = data.split(":")[1];
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text: `🚀 Veröffentliche Story \`${storyId}\` auf Instagram…`,
        parse_mode: "Markdown",
      });
      await triggerGitHub(env, "publish_story", { story_id: storyId });
      return new Response("OK");
    }

    if (data === "story_regen") {
      await tgApi(env, "sendMessage", {
        chat_id: chatId,
        text: "🔄 Suche einen anderen Beitrag und erstelle einen neuen Story-Entwurf…",
      });
      await triggerGitHub(env, "daily_story_draft", { chat_id: chatId });
      return new Response("OK");
    }

    if (data.startsWith("reject:")) {
      const draftId = data.split(":")[1];
      await env.STATE_KV.delete(`draft:${draftId}`);
      await tgApi(env, "sendMessage", { chat_id: chatId, text: "❌ Entwurf verworfen." });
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
  } else if (text === "/vorschlag") {
    fileId = "ARCHIVE";
    mediaType = "photo";
  } else if (text === "/story") {
    await tgApi(env, "sendMessage", {
      chat_id: chatId,
      text: "⏳ Erstelle einen neuen Story-Entwurf aus deinen bisherigen Instagram-Beiträgen…",
    });
    await triggerGitHub(env, "daily_story_draft", { chat_id: chatId });
    return new Response("OK");
  }

  if (!fileId) {
    await tgApi(env, "sendMessage", {
      chat_id: chatId,
      text: "👋 Hallo Kevin!\n\nSende mir **ein oder mehrere Fotos/Videos** vom Buch (gerne auch mehrere Clips für ein geschnittenes Reel!) – oder tippe `/vorschlag`.",
      parse_mode: "Markdown",
    });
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
    text: `📥 *Material #${n} gespeichert!* (${mediaType === "video" ? "Video" : "Foto"})\nDu kannst jetzt einfach **noch weitere Videos/Fotos senden** (z. B. für einen gemeinsamen Reel-Schnitt oder Multi-Foto-Karussell) – oder direkt auf **Weiter** klicken.`,
    parse_mode: "Markdown",
    reply_markup: {
      inline_keyboard: [
        [{ text: `➡️ Weiter mit ${n} Datei${n > 1 ? "en" : ""}`, callback_data: "collect:go" }],
        [{ text: "🗑️ Auswahl verwerfen", callback_data: "collect:clear" }],
      ],
    },
  });
  return new Response("OK");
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
  if (body.object !== "instagram") return new Response("OK");
  for (const entry of body.entry || []) {
    for (const ch of entry.changes || []) {
      if (ch.field !== "comments") continue;
      const v = ch.value || {};
      const commentId = v.id;
      const text = (v.text || "").toUpperCase();
      if (!commentId || !text) continue;
      if (v.from?.id && String(v.from.id) === String(env.META_IG_USER_ID)) continue;

      let matchedBook = null;
      if (/\bTIERE\b/.test(text)) matchedBook = "TIERE";
      else if (/\bBERUFE\b/.test(text)) matchedBook = "BERUFE";
      if (!matchedBook) continue;

      const dedupKey = `dm_sent:${commentId}`;
      if (await env.STATE_KV.get(dedupKey)) continue;
      await env.STATE_KV.put(dedupKey, "1", { expirationTtl: 2592000 });

      const link = BOOK_LINKS[matchedBook];
      const msgText =
        matchedBook === "TIERE"
          ? `Hallo! 🐾 Schön, dass dir unser Tier-ABC gefällt! Hier ist der direkte Amazon-Link zu „K wie Kinderbuch: Tiere“ (11,99 €): ${link} 📚✨`
          : `Hallo! 🚒 Schön, dass dir unser Berufe-ABC gefällt! Hier ist der direkte Amazon-Link zu „K wie Kinderbuch: Berufe“ (11,99 €): ${link} 📚✨`;

      if (env.META_ACCESS_TOKEN && env.META_IG_USER_ID) {
        await fetch(
          `https://graph.facebook.com/v21.0/${env.META_IG_USER_ID}/messages?access_token=${encodeURIComponent(env.META_ACCESS_TOKEN)}`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              recipient: { comment_id: commentId },
              message: { text: msgText },
            }),
          }
        );
      }
    }
  }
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
