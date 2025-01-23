export function strip(html: string) {
  if (!html) return "";
  if (typeof html != "string") html = String(html)
  let doc = new DOMParser().parseFromString(html, "text/html");
  doc.querySelectorAll("p,h1,h2,h3,h4,h5,h6").forEach((x) => (x.textContent += "\n"));
  doc.querySelectorAll("br").forEach((x) => (x.outerHTML = "\n"));
  return doc.body.textContent || "";
}