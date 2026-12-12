globalThis.oracleJob = function oracleJob(address) {
  const url = new URL(address);
  const prefixes = {
    "https://eeho.fa.us2.oraclecloud.com": "/hcmUI/CandidateExperience/en/sites/jobsearch/job/",
    "https://careers.oracle.com": "/en/sites/jobsearch/job/",
  };
  const prefix = prefixes[url.origin];
  if (!prefix || !url.pathname.startsWith(prefix)) return null;
  const match = /^(\d+)(?:\/(apply)(?:\/[\w-]+)*)?\/?$/.exec(url.pathname.slice(prefix.length));
  return match ? { origin: url.origin, id: match[1], applying: Boolean(match[2]) } : null;
};

globalThis.oracleRaceChoices = [
  "American Indian or Alaska Native",
  "Asian",
  "Black or African American",
  "Native Hawaiian or other Pacific Islander",
  "White",
];
