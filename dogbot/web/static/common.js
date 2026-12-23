// Shared by both pages: icons, header and small helpers.
const HEADERS = { "X-Requested-With": "dogbot" };

const ICONS = {
  upload: '<path d="M12 16V4m0 0L7 9m5-5 5 5M4 16v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  image: '<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="9" cy="9" r="1.8"/><path d="m21 15-4.5-4.5L6 21"/>',
  star: '<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/>',
  check: '<path d="m5 12 5 5 9-10"/>',
  warn: '<path d="M12 8v5m0 3.5v.01M10.3 3.9 2.4 17.5A2 2 0 0 0 4.1 20.5h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/>',
  cross: '<path d="M6 6l12 12M18 6 6 18"/>',
  spinner: '<path d="M12 3a9 9 0 1 0 9 9"/>',
  trash: '<path d="M4 7h16M10 11v6m4-6v6M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M9 7V4h6v3"/>',
  left: '<path d="m15 5-7 7 7 7"/>',
  right: '<path d="m9 5 7 7-7 7"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  external: '<path d="M14 4h6v6m0-6-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
};

function icon(name) {
  return `<svg viewBox="0 0 24 24" aria-hidden="true">${ICONS[name]}</svg>`;
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function renderHeader(active) {
  const header = document.querySelector("header");
  header.innerHTML = `
    <div class="brand"><span class="logo">🐕</span><span>DogBot9000</span></div>
    <nav>
      <a href="/" class="${active === "upload" ? "active" : ""}">${icon("upload")}<span>Upload</span></a>
      <a href="/gallery" class="${active === "gallery" ? "active" : ""}">${icon("grid")}<span>Gallery</span></a>
    </nav>`;
}

function toast(message, type = "") {
  let box = document.querySelector(".toasts");
  if (!box) {
    box = el("div", "toasts");
    document.body.append(box);
  }
  const node = el("div", `toast ${type}`, message);
  box.append(node);
  setTimeout(() => node.remove(), 4000);
}

async function fetchCounts() {
  const counts = {};
  await Promise.all(["normal", "secret"].map(async (kind) => {
    const response = await fetch(`/api/pictures/${kind}`);
    counts[kind] = (await response.json()).pictures.length;
  }));
  return counts;
}
