import "@testing-library/jest-dom";

if (typeof HTMLDialogElement !== "undefined") {
  HTMLDialogElement.prototype.showModal ??= function showModalPolyfill() {
    this.setAttribute("open", "");
  };
  HTMLDialogElement.prototype.close ??= function closePolyfill() {
    this.removeAttribute("open");
  };
}

if (typeof Element !== "undefined") {
  Element.prototype.scrollIntoView ??= () => {};
}
