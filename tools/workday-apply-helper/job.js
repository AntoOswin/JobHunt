function workdayJob(address) {
  const url = new URL(address);
  if (url.protocol !== "https:" || url.port) return null;
  const hosted = url.hostname.endsWith(".myworkdayjobs.com");
  const recruiting = url.hostname.endsWith(".myworkdaysite.com") && url.pathname.startsWith("/recruiting/");
  if (!hosted && !recruiting) return null;
  const match = /^(.*\/job\/[^/]+(?:\/(?!apply(?:\/|$))[^/]+)*)(\/apply(?:\/.*)?)?\/?$/i.exec(url.pathname);
  return match ? { key: url.origin + match[1], applying: Boolean(match[2]) } : null;
}
