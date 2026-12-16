function workdayJob(address) {
  const url = new URL(address);
  if (url.protocol !== "https:" || url.port) return null;
  const hosted = url.hostname.endsWith(".myworkdayjobs.com");
  const recruiting = url.hostname.endsWith(".myworkdaysite.com") && url.pathname.startsWith("/recruiting/");
  if (!hosted && !recruiting) return null;
  const match = /^(.*\/job\/[^/]+(?:\/(?!apply(?:\/|$))[^/]+)*)(\/apply(?:\/.*)?)?\/?$/i.exec(url.pathname);
  return match ? { key: url.origin + match[1], applying: Boolean(match[2]) } : null;
}

// Site paths distinguish tenants sharing a myworkdaysite.com recruiting host.
function workdaySite(address) {
  if (!workdayJob(address)) return null;
  const url = new URL(address);
  const prefix = url.pathname.split(/\/job\//i)[0].replace(/^\/[a-z]{2}-[a-z]{2}\//i, "/");
  if (!prefix || /%|\\|\/\//.test(prefix) || url.username || url.password) return null;
  return url.origin + prefix;
}

function workdayEmployer() {
  return location.pathname.startsWith("/recruiting/") ? location.pathname.split("/")[2] : location.hostname.split(".")[0];
}
