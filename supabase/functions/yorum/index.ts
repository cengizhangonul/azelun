// Azelun burç yorumları: genel (12 burç, herkese aynı, önbellekli) ve kişisel (Burç+ ya da ayda 1 ücretsiz).
// Gizli anahtarlar Supabase "Edge Function Secrets" içinde: OPENAI_API_KEY, RC_SECRET (RevenueCat gizli anahtarı),
// isteğe bağlı OPENAI_MODEL (varsayılan gpt-6.1-terra).
import "jsr:@supabase/functions-js/edge-runtime.d.ts";
import { createClient } from "jsr:@supabase/supabase-js@2";

const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
const MODEL = Deno.env.get("OPENAI_MODEL") || "gpt-6.1-terra";
const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-client-info", "Access-Control-Allow-Methods": "POST, OPTIONS" };
const BRC_TR = ["Koç","Boğa","İkizler","Yengeç","Aslan","Başak","Terazi","Akrep","Yay","Oğlak","Kova","Balık"];
const BRC_EN = ["Aries","Taurus","Gemini","Cancer","Leo","Virgo","Libra","Scorpio","Sagittarius","Capricorn","Aquarius","Pisces"];
const SKU = { aylik: "com.azelun.app.burcplus.aylik", yillik: "com.azelun.app.burcplus.yillik", rapor: "com.azelun.app.rapor2027" };

const j = (o: unknown, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { ...CORS, "Content-Type": "application/json" } });
const temiz = (x: unknown, n: number) => String(x ?? "").replace(/[\u0000-\u001f<>{}\[\]`]/g, " ").replace(/\s+/g, " ").trim().slice(0, n);

function istanbulBugun() { return new Date(Date.now() + 3 * 3600e3).toISOString().slice(0, 10); }
function anahtarYap(donem: string, tarih: string) {
  if (donem === "gun") return tarih;
  if (donem === "ay") return tarih.slice(0, 7);
  const y = +tarih.slice(0, 4), m = +tarih.slice(5, 7);
  return String(m === 12 ? y + 1 : y);
}

// Yorum dili: telefonun dili. tr ve en kendi istemleriyle; diğer diller İngilizce istemle yazılır, çıktı o dilde istenir.
const DILLER: Record<string, string> = { de: "German", fr: "French", es: "Spanish", it: "Italian", pt: "Portuguese", nl: "Dutch", sv: "Swedish", nb: "Norwegian", da: "Danish", fi: "Finnish", pl: "Polish", cs: "Czech", sk: "Slovak", hu: "Hungarian", ro: "Romanian", bg: "Bulgarian", el: "Greek", ru: "Russian", uk: "Ukrainian", ar: "Arabic", he: "Hebrew", fa: "Persian", hi: "Hindi", id: "Indonesian", ms: "Malay", th: "Thai", vi: "Vietnamese", ja: "Japanese", ko: "Korean", zh: "Chinese (Simplified)", az: "Azerbaijani", ka: "Georgian", hr: "Croatian", sr: "Serbian (Latin script)", sl: "Slovenian", lt: "Lithuanian", lv: "Latvian", et: "Estonian", ca: "Catalan", kk: "Kazakh", uz: "Uzbek (Latin script)" };
function dilAl(x: unknown) {
  let d = String(x || "").toLowerCase().replace("_", "-").split("-")[0];
  if (d === "no" || d === "nn") d = "nb";
  return d === "tr" || d === "en" || DILLER[d] ? d : "en";
}
const yazDil = (dil: string) => dil === "tr" ? "Türkçe yaz." : dil === "en" ? "Write in English." : `Write every text value in the JSON (headline, section titles, scale labels, suggestion, sky notes) in ${DILLER[dil]}, naturally, as a native speaker would. Keep the JSON keys in English.`;

const OLC = ["ruh_hali", "enerji", "ask", "is_okul", "para"];
function dogrula(v: any, donem: string) {
  if (!v || typeof v !== "object") return null;
  const parca = donem === "gun" ? 3 : donem === "ay" ? 3 : 4;
  const olcek: any = {};
  for (const k of OLC) { const a = v.olcek?.[k]; const p = Math.max(1, Math.min(5, Math.round(+(a?.[0])) || 3)); olcek[k] = [p, temiz(a?.[1], 18) || "Dengeli"]; }
  const govde = (Array.isArray(v.govde) ? v.govde : []).slice(0, parca).map((g: any) => [temiz(g?.[0], 40), temiz(g?.[1], 420)]).filter((g: string[]) => g[0] && g[1]);
  if (!temiz(v.baslik, 90) || govde.length < parca) return null;
  return { baslik: temiz(v.baslik, 90), olcek, govde, oneri: temiz(v.oneri, 200), kucuk_bilgi: (Array.isArray(v.kucuk_bilgi) ? v.kucuk_bilgi : []).slice(0, 3).map((x: unknown) => temiz(x, 40)).filter(Boolean) };
}

const KURAL_TR = `Kurallar: Sıcak, samimi, duygusal ve "sen" diliyle yaz; 18–40 yaş kadınlara hitap et. Burç terimlerini metinde açıklama, metin gündelik dille yazılsın. Kesin kehanet, korkutucu ifade, tıbbi tavsiye, teşhis, ilaç, gebelik, doğurganlık, "güvenli gün" ya da doğum kontrolü hakkında hiçbir şey yazma. Para konusunda yatırım tavsiyesi verme. Kumar, alkol önerme. Eğlence ve kendini tanıma amaçlıdır. Yalnızca JSON döndür.`;
const KURAL_EN = `Rules: Write warmly and emotionally, addressing the reader as "you"; the audience is women aged 18–40. Use everyday language, don't explain astrology jargon. No certain predictions, nothing frightening, no medical advice, diagnosis, medication, pregnancy, fertility, "safe days" or birth control. No investment advice. Don't suggest gambling or alcohol. For entertainment and self-reflection. Return JSON only.`;

function sema(donem: string, en: boolean, cev = "") {
  const parca = donem === "gun"
    ? (en ? (cev ? `3 sections whose titles are the ${cev} translation of "Your feelings", "Love and relationships", "Work, school and money"` : `3 sections titled exactly "Your feelings", "Love and relationships", "Work, school and money"`) : `3 bölüm, başlıkları tam olarak "Duyguların", "Aşk ve ilişkiler", "İş, okul ve para"`)
    : donem === "ay"
      ? (en ? `3 sections, each titled with a date range and a one-word theme, e.g. "24–31 Dec · Longing", covering the rest of this month and next month` : `3 bölüm, her başlık tarih aralığı ve tek kelimelik tema, örn. "24–31 Aralık · Özlem"; bu ayın kalanı ve gelecek ayı kapsasın`)
      : (en ? (cev ? `4 sections whose titles are the ${cev} words for "Winter", "Spring", "Summer", "Autumn"` : `4 sections titled "Winter", "Spring", "Summer", "Autumn"`) : `4 bölüm, başlıkları "Kış", "İlkbahar", "Yaz", "Sonbahar"`);
  return en
    ? `JSON shape: {"baslik": short headline (max 60 chars), "olcek": {"ruh_hali":[1-5,"one-word label"],"enerji":[..],"ask":[..],"is_okul":[..],"para":[..]}, "govde": [[section title, 2–3 sentences], ...] with ${parca}, "oneri": one gentle suggestion sentence, "kucuk_bilgi": [up to 3 short sky notes, ONLY from the sky facts given; empty array if none given]}`
    : `JSON biçimi: {"baslik": kısa başlık (en çok 60 karakter), "olcek": {"ruh_hali":[1-5,"tek kelime etiket"],"enerji":[..],"ask":[..],"is_okul":[..],"para":[..]}, "govde": [[bölüm başlığı, 2–3 cümle], ...] ${parca}, "oneri": tek cümlelik nazik öneri, "kucuk_bilgi": [en çok 3 kısa gökyüzü notu, YALNIZCA verilen gökyüzü bilgilerinden; verilmediyse boş dizi]}`;
}

async function openai(sistem: string, kullanici: string) {
  const r = await fetch("https://api.openai.com/v1/chat/completions", {
    method: "POST",
    headers: { "Authorization": `Bearer ${Deno.env.get("OPENAI_API_KEY")}`, "Content-Type": "application/json" },
    body: JSON.stringify({ model: MODEL, response_format: { type: "json_object" }, max_completion_tokens: 1800, messages: [{ role: "system", content: sistem }, { role: "user", content: kullanici }] }),
  });
  if (!r.ok) throw new Error("openai " + r.status + " " + (await r.text()).slice(0, 200));
  const d = await r.json();
  return JSON.parse(d.choices?.[0]?.message?.content || "{}");
}

async function genelGetir(burc: number, donem: string, anahtar: string, dil: string, gok: string) {
  const { data } = await db.from("genel_yorum").select("veri").eq("burc", burc).eq("donem", donem).eq("anahtar", anahtar).eq("dil", dil).maybeSingle();
  if (data) return data.veri;
  const en = dil !== "tr", ad = (en ? BRC_EN : BRC_TR)[burc];
  const ne = donem === "gun" ? (en ? `today (${anahtar})` : `bugün (${anahtar})`) : donem === "ay" ? (en ? `the month ${anahtar}` : `${anahtar} ayı`) : (en ? `the year ${anahtar}` : `${anahtar} yılı`);
  let v = null;
  for (let i = 0; i < 2 && !v; i++) v = dogrula(await openai(`${en ? "You write general horoscopes for a period and cycle tracking app." : "Bir regl ve döngü takip uygulaması için genel burç yorumları yazıyorsun."} ${en ? KURAL_EN : KURAL_TR}\n${sema(donem, en, DILLER[dil] || "")}`,
    `${en ? "Sign" : "Burç"}: ${ad}. ${en ? "Period" : "Dönem"}: ${ne}. ${gok ? (en ? "Sky facts: " : "Gökyüzü bilgileri: ") + gok : ""} ${yazDil(dil)}`), donem);
  if (!v) throw new Error("gecersiz cikti");
  await db.from("genel_yorum").upsert({ burc, donem, anahtar, dil, veri: v }, { onConflict: "burc,donem,anahtar,dil", ignoreDuplicates: true });
  const again = await db.from("genel_yorum").select("veri").eq("burc", burc).eq("donem", donem).eq("anahtar", anahtar).eq("dil", dil).maybeSingle();
  return again.data?.veri || v;
}

async function hak(uid: string, donem: string) {
  const sec = Deno.env.get("RC_SECRET");
  if (!sec) return false;
  const r = await fetch(`https://api.revenuecat.com/v1/subscribers/${encodeURIComponent(uid)}`, { headers: { Authorization: `Bearer ${sec}` } });
  if (!r.ok) return false;
  const s = (await r.json()).subscriber || {};
  const now = Date.now();
  const gecerli = (x: any) => !!x && (!x.expires_date || Date.parse(x.expires_date) > now) && !x.refunded_at;
  // iOS ürün kimliği "com.azelun.app.burcplus.aylik"; Google Play abonelikleri temel plan ekiyle
  // "com.azelun.app.burcplus.aylik:aylik" biçiminde de görünebilir. İki biçim de kabul edilir.
  const aktif = (sku: string) => Object.entries(s.subscriptions || {}).some(([k, x]) => (k === sku || k.startsWith(sku + ":")) && gecerli(x));
  const rapor = Object.entries(s.non_subscriptions || {}).some(([k, list]: [string, any]) =>
    (k === SKU.rapor || k.startsWith(SKU.rapor + ":")) && Array.isArray(list) && list.some((p: any) => !p?.refunded_at && !p?.is_refunded));
  // Yedek yol: burc_plus hakkı (entitlement) etkinse, onu açan ürün kimliğine bakılır.
  const e = s.entitlements?.burc_plus;
  const ep = e && gecerli(e) ? String(e.product_identifier || "") : "";
  const eUrun = (sku: string) => !!ep && (ep === sku || ep.startsWith(sku + ":"));
  if (donem === "yil") return aktif(SKU.yillik) || rapor || eUrun(SKU.yillik) || eUrun(SKU.rapor);
  return aktif(SKU.aylik) || aktif(SKU.yillik) || eUrun(SKU.aylik) || eUrun(SKU.yillik);
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  if (req.method !== "POST") return j({ hata: "yontem" }, 405);
  let b: any; try { b = await req.json(); } catch { return j({ hata: "govde" }, 400); }
  const burc = +b.burc, donem = String(b.donem), dil = dilAl(b.dil);
  if (!(burc >= 0 && burc <= 11 && Number.isInteger(burc)) || !["gun", "ay", "yil"].includes(donem)) return j({ hata: "parametre" }, 400);
  let tarih = /^\d{4}-\d{2}-\d{2}$/.test(b.tarih) ? b.tarih : istanbulBugun();
  if (Math.abs(Date.parse(tarih) - Date.parse(istanbulBugun())) > 1.5 * 864e5) tarih = istanbulBugun();
  const anahtar = anahtarYap(donem, tarih), gok = temiz(b.gok, 120);
  try {
    if (b.tur !== "kisi") return j({ veri: await genelGetir(burc, donem, anahtar, dil, gok) });

    // Uygulama kimliği: "azl_<uuid>". Uygulamanın ilk sürümleri kimliği öneksiz gönderdiği için o biçim de kabul edilir.
    const ham = String(b.uid || "").toLowerCase();
    const uid = ham.startsWith("azl_") ? ham : "azl_" + ham;
    if (!/^azl_[0-9a-f-]{36}$/.test(uid)) return j({ hata: "uid" }, 400);
    const bugun = istanbulBugun();
    const { data: say } = await db.from("istek_sayaci").select("adet").eq("uid", uid).eq("gun", bugun).maybeSingle();
    if ((say?.adet || 0) >= 30) return j({ hata: "limit" }, 429);
    await db.from("istek_sayaci").upsert({ uid, gun: bugun, adet: (say?.adet || 0) + 1 });

    const onb = await db.from("kisi_yorum").select("veri,ucretsiz").eq("uid", uid).eq("donem", donem).eq("anahtar", anahtar).eq("dil", dil).maybeSingle();
    let odenmis = await hak(uid, donem);
    // Satın almanın hemen ardından RevenueCat kaydı birkaç saniye gecikebilir: uygulama "abone" diyorsa bir kez daha bakılır.
    if (!odenmis && b.abone === true) { await new Promise((r) => setTimeout(r, 2000)); odenmis = await hak(uid, donem); }
    if (onb.data && (odenmis || onb.data.ucretsiz)) return j({ veri: onb.data.veri, ucretsiz: onb.data.ucretsiz });
    let ucretsiz = false;
    if (!odenmis) {
      if (donem !== "gun" || !b.ucretsiz) return j({ hata: "abonelik" }, 402);
      const { data: once } = await db.from("kisi_yorum").select("anahtar").eq("uid", uid).eq("ucretsiz", true).like("anahtar", tarih.slice(0, 7) + "%").neq("anahtar", tarih).limit(1);
      if (once && once.length) return j({ hata: "aylik_hak" }, 402);
      ucretsiz = true;
    }
    const h = b.harita || {}, en = dil !== "tr", B = en ? BRC_EN : BRC_TR;
    const ay = Number.isInteger(h.ay) && h.ay >= 0 && h.ay < 12 ? B[h.ay] : "", as = Number.isInteger(h.as) && h.as >= 0 && h.as < 12 ? B[h.as] : "";
    const ozet = (Array.isArray(b.ozet) ? b.ozet : []).slice(0, 4).map((x: unknown) => temiz(x, 60)).filter((x: string) => /^[\p{L} ,.'’-]+$/u.test(x));
    const genel = await genelGetir(burc, donem, anahtar, dil, gok);
    const kul = [
      `${en ? "Sun sign" : "Güneş burcu"}: ${B[burc]}${ay ? `, ${en ? "Moon" : "Ay"}: ${ay}` : ""}${as ? `, ${en ? "Rising" : "Yükselen"}: ${as}` : ""}.`,
      `${en ? "Period" : "Dönem"}: ${donem === "gun" ? tarih : anahtar}.`,
      gok ? `${en ? "Sky facts" : "Gökyüzü bilgileri"}: ${gok}.` : "",
      ozet.length ? `${en ? "What she shared about her week (use gently, never medically)" : "Haftası hakkında paylaştıkları (nazikçe kullan, asla tıbbi yorumlama)"}: ${ozet.join("; ")}.` : "",
      `${en ? "General reading scales for her sign" : "Burcunun genel yorum ölçekleri"}: ${JSON.stringify(genel.olcek)}. ${en ? "Her personal scales should reflect her chart and week; where they differ from the general reading, the text should make the reason felt." : "Kişisel ölçekler haritasını ve haftasını yansıtsın; genel yorumdan farklı olduğu yerde metin bunun nedenini hissettirsin."}`,
      yazDil(dil),
    ].filter(Boolean).join("\n");
    let v = null;
    for (let i = 0; i < 2 && !v; i++) v = dogrula(await openai(`${en ? "You write a personal horoscope based on the person's sun, moon and rising signs." : "Kişinin güneş, ay ve yükselen burcuna göre kişiye özel burç yorumu yazıyorsun."} ${en ? KURAL_EN : KURAL_TR}\n${sema(donem, en, DILLER[dil] || "")}`, kul), donem);
    if (!v) throw new Error("gecersiz cikti");
    await db.from("kisi_yorum").upsert({ uid, donem, anahtar, dil, veri: v, ucretsiz });
    return j({ veri: v, ucretsiz });
  } catch (e) {
    console.error(String(e));
    return j({ hata: "uretim" }, 503);
  }
});
