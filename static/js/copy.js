// "Copy" buttons: <button data-copy="#element-id">. Works without the Clipboard API by
// selecting the text so it can be copied manually. Delegated, so it also works for content
// updated in place (page-swap.js).
document.addEventListener("click", function (evt) {
  var button = evt.target.closest && evt.target.closest("[data-copy]");
  if (!button) return;
  var target = document.querySelector(button.getAttribute("data-copy"));
  if (!target) return;
  var text = target.value !== undefined ? target.value : target.textContent;
  var done = function () {
    var original = button.textContent;
    button.textContent = "Copied!";
    setTimeout(function () { button.textContent = original; }, 2000);
  };
  if (navigator.clipboard && window.isSecureContext) {
    navigator.clipboard.writeText(text).then(done);
  } else {
    target.focus();
    if (target.select) target.select();
    try { document.execCommand("copy"); done(); } catch (e) { /* user can copy manually */ }
  }
});
