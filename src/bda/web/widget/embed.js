/* Billing dispute widget, embed script.
 *
 * On the tenant's page:
 *   <div id="billing-help"></div>
 *   <script src="https://<service>/widget/embed.js" data-target="#billing-help" data-tenant="tenant-a"
 *           data-token-url="/api/billing-widget-token" data-accent="#3355cc"></script>
 *
 * data-token-url is the tenant's own backend endpoint: it returns {"token": ...} for the signed-in customer,
 * signed with the tenant's Ed25519 private key. The widget runs in an iframe on this service's origin, so the
 * customer token never touches the tenant's page scripts beyond this hand-off, and the host page cannot read the
 * widget's data.
 */
(function () {
  var me = document.currentScript;
  var base = new URL(me.src).origin;
  var target = document.querySelector(me.dataset.target || "#billing-help");
  if (!target) return;
  var accent = /^#[0-9a-fA-F]{6}$/.test(me.dataset.accent || "") ? me.dataset.accent.slice(1) : "";
  var frame = document.createElement("iframe");
  frame.src = base + "/widget/?tenant=" + encodeURIComponent(me.dataset.tenant || "") + (accent ? "&accent=" + accent : "");
  frame.title = "Billing help";
  frame.style.cssText = "width:100%;min-height:520px;border:0;display:block";
  target.appendChild(frame);

  function fetchToken() {
    return fetch(me.dataset.tokenUrl, { method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify(window.BDA_WIDGET_CONTEXT || {}) })
      .then(function (r) { if (!r.ok) throw new Error("token " + r.status); return r.json(); });
  }
  window.addEventListener("message", function (e) {
    if (e.origin !== base || e.source !== frame.contentWindow) return;
    if (e.data && e.data.type === "bda:need-token") {
      fetchToken().then(function (t) {
        frame.contentWindow.postMessage({ type: "bda:token", token: t.token }, base);
      }).catch(function () {
        frame.contentWindow.postMessage({ type: "bda:token-error" }, base);
      });
    }
    if (e.data && e.data.type === "bda:height" && typeof e.data.height === "number") {
      frame.style.height = Math.max(420, Math.min(1400, e.data.height)) + "px";
    }
  });
  window.BDA_WIDGET = { refresh: function () { frame.contentWindow.postMessage({ type: "bda:refresh" }, base); } };
})();
