// リンク一覧は index.html に直接記述しています（JavaScriptが無効でも表示されます）。
// このスクリプトは補助機能のみを担当します：GA4計測、季節の切り替え、年表示。

/**
 * 日付判定に使う「今日」の月日を返します。
 * 基準は日本時間（Asia/Tokyo）。URLに ?date=MM-DD がある場合は表示確認用にその日付を使います。
 */
function getTodayMonthDay() {
  const override =
    typeof URLSearchParams !== "undefined"
      ? new URLSearchParams(location.search).get("date")
      : null;
  if (override && /^\d{1,2}-\d{1,2}$/.test(override)) {
    const [month, day] = override.split("-").map(Number);
    const daysInMonth = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
    if (month >= 1 && month <= 12 && day >= 1 && day <= daysInMonth[month - 1]) {
      return { month: month - 1, day };
    }
  }
  try {
    const parts = new Intl.DateTimeFormat("en-US", {
      timeZone: "Asia/Tokyo",
      month: "numeric",
      day: "numeric",
    }).formatToParts(new Date());
    const value = (type) => Number(parts.find((p) => p.type === type).value);
    return { month: value("month") - 1, day: value("day") };
  } catch (e) {
    const now = new Date();
    return { month: now.getMonth(), day: now.getDate() };
  }
}

/**
 * クリスマス期間（12/24-25）にアバター画像をクリスマス仕様に差し替えます。
 */
function applySeasonalAvatar() {
  const { month, day } = getTodayMonthDay();
  if (month === 11 && (day === 24 || day === 25)) {
    const avatar = document.querySelector(".profile__avatar");
    if (avatar) {
      avatar.src = "./assets/images/avatar_christmas.jpg";
      avatar.alt = "Taiyakidos のクリスマスプロフィール画像";
    }
  }
}

/**
 * 誕生日（12/10）だけ、ヘッダー風テーマ（birthday.css）を style.css の後ろに追加で読み込みます。
 * birthday.css は差分のみを定義しているため、差し替えではなく追加読み込みにしています。
 */
function applyBirthdayTheme() {
  const { month, day } = getTodayMonthDay();
  if (month === 11 && day === 10 && !document.getElementById("birthday-theme")) {
    const link = document.createElement("link");
    link.id = "birthday-theme";
    link.rel = "stylesheet";
    link.href = "./css/birthday.css";
    document.head.appendChild(link);
  }
}

/**
 * 「最新の活動」タイムライン用のフィード定義。
 * JSONは GitHub Actions が各サービスのRSSから自動生成します
 * （{ articles: [{ title, url, date, dateLabel }] } 形式）。
 */
const ACTIVITY_FEEDS = [
  {
    jsonPath: "./data/note.json",
    fallbackUrl: "https://note.com/taiyakidos",
    fallbackTitle: "note のページを見る",
    label: "note",
    allowedHosts: ["note.com"],
    accent: "var(--color-note)",
    icon:
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 493 493" aria-hidden="true"><path d="m139.57,142.06c41.19,0,97.6-2.09,138.1-1.04,54.34,1.39,74.76,25.06,75.45,83.53.69,33.06,0,127.73,0,127.73h-58.79c0-82.83.35-96.5,0-122.6-.69-22.97-7.25-33.92-24.9-36.01-18.69-2.09-71.07-.35-71.07-.35v158.96h-58.79v-210.22Z"/></svg>',
  },
  {
    jsonPath: "./data/youtube.json",
    fallbackUrl: "https://www.youtube.com/@Taiyakidos",
    fallbackTitle: "YouTube のページを見る",
    label: "YouTube",
    allowedHosts: ["www.youtube.com", "youtube.com"],
    accent: "var(--color-youtube)",
    icon:
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" aria-hidden="true"><path d="M23.5 6.2a3.01 3.01 0 0 0-2.12-2.13C19.5 3.5 12 3.5 12 3.5s-7.5 0-9.38.57A3.01 3.01 0 0 0 .5 6.2 31.5 31.5 0 0 0 0 12a31.5 31.5 0 0 0 .5 5.8 3.01 3.01 0 0 0 2.12 2.13C4.5 20.5 12 20.5 12 20.5s7.5 0 9.38-.57a3.01 3.01 0 0 0 2.12-2.13A31.5 31.5 0 0 0 24 12a31.5 31.5 0 0 0-.5-5.8zM9.75 15.52V8.48L15.82 12l-6.07 3.52z"/></svg>',
  },
  {
    jsonPath: "./data/misskey.json",
    fallbackUrl: "https://misskey.io/@Taiyakidos",
    fallbackTitle: "Misskey のページを見る",
    label: "Misskey",
    allowedHosts: ["misskey.io"],
    accent: "var(--color-misskey)",
    icon:
      '<picture><source srcset="./assets/icons/misskey.webp" type="image/webp" /><img src="./assets/icons/misskey.png" alt="" width="20" height="20" loading="lazy" decoding="async" /></picture>',
  },
];

/**
 * 全フィードを読み込み、各フィードの最新1件だけを日付の新しい順に並べて
 * 「最新の活動」セクションに表示します。
 * 1件も取得できない場合はセクションを表示しません。
 */
async function loadActivity() {
  const section = document.getElementById("activity");
  const list = document.getElementById("activity-list");
  if (!section || !list) return;

  const results = await Promise.allSettled(
    ACTIVITY_FEEDS.map(async (feed) => {
      const res = await fetch(feed.jsonPath, { cache: "no-cache" });
      if (!res.ok) throw new Error(feed.jsonPath);
      const data = await res.json();
      const articles = Array.isArray(data.articles) ? data.articles : [];
      return articles
        .filter((article) => {
          try {
            const url = new URL(article.url);
            return url.protocol === "https:" && feed.allowedHosts.includes(url.hostname);
          } catch {
            return false;
          }
        })
        .map((article) => ({ ...article, feed }));
    })
  );
  const items = results
    .filter((r) => r.status === "fulfilled")
    .map((r) => r.value[0])
    .filter(Boolean)
    .sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));
  if (!items.length) {
    // 全フィードの取得に失敗した場合はセクションを消さず、
    // 各サービスのページへのリンクを代わりに表示する
    for (const feed of ACTIVITY_FEEDS) {
      items.push({
        title: feed.fallbackTitle,
        url: feed.fallbackUrl,
        date: "",
        dateLabel: "",
        feed,
        fallback: true,
      });
    }
  }

  for (const article of items) {
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.className = "activity-item";
    link.href = article.url;
    link.rel = "noopener noreferrer";
    link.style.setProperty("--accent", article.feed.accent);

    const icon = document.createElement("span");
    icon.className = "activity-item__icon";
    icon.innerHTML = article.feed.icon;

    const texts = document.createElement("span");
    texts.className = "activity-item__texts";
    const title = document.createElement("span");
    title.className = "activity-item__title";
    title.textContent = article.title;
    const meta = document.createElement("span");
    meta.className = "activity-item__meta";
    const service = document.createElement("span");
    service.textContent = article.feed.label;
    const date = document.createElement("time");
    date.dateTime = article.date;
    date.textContent = article.dateLabel;
    if (article.fallback) {
      meta.append(service);
    } else {
      meta.append(service, " ・ ", date);
    }
    texts.append(title, meta);

    link.append(icon, texts);
    item.appendChild(link);
    list.appendChild(item);
  }
  section.hidden = false;
}

document.addEventListener("DOMContentLoaded", () => {
  const linksNav = document.getElementById("links");
  if (linksNav) {
    linksNav.addEventListener("click", (e) => {
      const card = e.target.closest("a.link-card");
      if (!card || typeof gtag !== "function") return;
      gtag("event", "link_click", {
        link_label: card.dataset.label || "",
        link_group: card.dataset.group || "",
        link_url: card.protocol === "mailto:" ? "mailto:" : card.href,
      });
    });
  }
  const activityList = document.getElementById("activity-list");
  if (activityList) {
    activityList.addEventListener("click", (e) => {
      const link = e.target.closest("a.activity-item");
      if (!link || typeof gtag !== "function") return;
      gtag("event", "link_click", {
        link_label:
          (function () {
            const el = link.querySelector(".activity-item__title");
            return el ? el.textContent : "";
          })() || "",
        link_group: "最新の活動",
        link_url: link.href,
      });
    });
  }
  // 機能ごとに独立して実行し、未対応の機能があっても他に影響しないようにする
  const safeRun = (fn) => {
    try {
      fn();
    } catch (e) {
      /* 未対応ブラウザではその機能だけが無効になる */
    }
  };
  if (typeof fetch === "function") {
    safeRun(loadActivity);
  }
  safeRun(applyBirthdayTheme);
  safeRun(applySeasonalAvatar);

  const yearElem = document.getElementById("year");
  if (yearElem) {
    // 年表示も日本時間にそろえる（訪問者の現地時間だと元旦前後にズレるため）
    try {
      yearElem.textContent = new Intl.DateTimeFormat("en-US", {
        timeZone: "Asia/Tokyo",
        year: "numeric",
      }).format(new Date());
    } catch (e) {
      yearElem.textContent = String(new Date().getFullYear());
    }
  }
});
