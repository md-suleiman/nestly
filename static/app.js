document.addEventListener("click", (e) => {
  const tab = e.target.closest("[data-tab]");
  if (tab)
    document.querySelectorAll("[data-tab]").forEach((item) => {
      const chosen = item === tab;
      item.classList.toggle("selected", chosen);
      item.setAttribute("aria-pressed", String(chosen));
      document.getElementById(item.dataset.tab).hidden = !chosen;
    });
  const near = e.target.closest("[data-near]");
  if (near) {
    const form = near.form,
      status = document.querySelector("#geostatus");
    const fail = () => {
      if (!near.closest("details").open) return;
      status.textContent =
        "Location unavailable. Choose a distance origin in the filters.";
      form.querySelector("details").open = true;
    };
    if (!navigator.geolocation) {
      fail();
      return;
    }
    status.textContent = "Finding your location...";
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        form.elements.origin.value = "";
        if (!near.closest("details").open) return;
        form.elements.lat.value = pos.coords.latitude;
        form.elements.lon.value = pos.coords.longitude;
        form.elements.sort.value = "distance";
        form.requestSubmit();
      },
      fail,
      { timeout: 10000 },
    );
  }
});
document.querySelector("[name=origin]")?.addEventListener("change", (e) => {
  e.target.form.elements.lat.value = "";
  e.target.form.elements.lon.value = "";
});

document.documentElement.classList.add("js");
document.addEventListener("change", event => {
  if (!event.target.matches("[data-autosubmit]")) return;
  const field=event.target, form=field.form;
  if (field.name==="sort" && field.value==="distance" && !form.elements.lat.value && !form.elements.origin.value) {
    form.querySelector(".filter-panel").open=true;
    document.querySelector("#geostatus").textContent="Choose a locality or use your location to sort by distance.";
    return;
  }
  form.requestSubmit();
});
document.addEventListener("click", event => {
  const menu = document.querySelector(".account-menu");
  if (menu && (!menu.contains(event.target) || event.target.closest("a"))) menu.open = false;
});
document.addEventListener("focusin", event => {
  const menu = document.querySelector(".account-menu[open]");
  if (menu && !menu.contains(event.target)) menu.open=false;
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape") {
    const menu = document.querySelector(".account-menu[open]");
    if (menu) { menu.open = false; menu.querySelector("summary").focus(); }
  }
});
document.addEventListener("submit", event => {
  const form = event.target;
  if (event.defaultPrevented) return;
  if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) {
    event.preventDefault();
    return;
  }
  if (form.dataset.submitting) { event.preventDefault(); return; }
  form.dataset.submitting = "true";
  form.setAttribute("aria-busy", "true");
  if (event.submitter) event.submitter.classList.add("working");
});
window.addEventListener("pageshow", () => {
  document.querySelectorAll("[data-submitting]").forEach(form => {
    delete form.dataset.submitting; form.removeAttribute("aria-busy");
  });
  document.querySelectorAll(".working").forEach(button => button.classList.remove("working"));
});
document.addEventListener("error", event => {
  const img = event.target;
  if (img.tagName === "IMG") {
    const fallback = document.createElement("span");
    fallback.className = "image-fallback";
    fallback.textContent = "Photograph unavailable";
    img.replaceWith(fallback);
  }
}, true);
const comparisonView = document.querySelector("#comparison-view");
if (comparisonView) {
  let queue = Promise.resolve();
  let revision = 0, pending = 0, polling = false;
  async function refresh(data, version) {
    const response = await fetch("/compare", {
      method: data ? "POST" : "GET", headers: {"X-Nestly-Fragment":"1"},
      body: data, cache: "no-store"
    });
    if (!response.ok) throw new Error("Comparison update failed");
    const doc = new DOMParser().parseFromString(await response.text(), "text/html");
    const next = doc.querySelector("#comparison-view");
    if (!next) throw new Error("Comparison unavailable");
    if (version !== revision || comparisonView.innerHTML === next.innerHTML) return;
    const y = window.scrollY;
    const active = document.activeElement;
    const controls = [...comparisonView.querySelectorAll("select, button")];
    const index = controls.indexOf(active);
    const bottomSpace = document.documentElement.scrollHeight - comparisonView.getBoundingClientRect().bottom - y;
    const top = comparisonView.getBoundingClientRect().top + y;
    comparisonView.style.minHeight = Math.max(0, y + innerHeight - top - bottomSpace + 2) + "px";
    comparisonView.dataset.revision = String(version);
    comparisonView.replaceChildren(...next.childNodes);
    const nav = 'nav a[href="/compare"]';
    document.querySelector(nav).replaceWith(doc.querySelector(nav));
    const target = [...comparisonView.querySelectorAll("select, button")][index];
    if (target && target.name === active.name && target.type === active.type) target.focus({preventScroll:true});
    window.scrollTo({top:y, behavior:"instant"});
  }
  comparisonView.addEventListener("submit", event => {
    event.preventDefault();
    const data = new FormData(event.target);
    const version = ++revision;
    pending++;
    queue = queue.then(() => refresh(data, version)).catch(() => {
      document.querySelector("#comparison-error").hidden = false;
    }).finally(() => pending--);
  });
  async function poll() {
    if (pending || polling || document.hidden) return;
    polling = true;
    try { await refresh(null, revision); } catch { /* Retain the last available comparison. */ }
    finally { polling = false; }
  }
  window.setInterval(poll, 6500);
  window.addEventListener("focus", poll);
  document.addEventListener("visibilitychange", poll);
}

document.querySelector(".password-toggle")?.addEventListener("click", event => {
  const input = document.querySelector("#account-password");
  input.type = input.type === "password" ? "text" : "password";
  event.currentTarget.textContent = input.type === "password" ? "Show password" : "Hide password";
});
document.querySelector(".auth form")?.addEventListener("invalid", event => {
  const message = document.querySelector(".auth-error");
  message.textContent = event.target.validationMessage;
  message.hidden = false;
}, true);
document.addEventListener("click", event => {
  const contact = event.target.closest("[data-contact]");
  if (contact) {
    const data = new FormData();
    data.set("csrf", contact.dataset.csrf);
    navigator.sendBeacon("/pg/" + contact.dataset.contact + "/contact", data);
  }
});
