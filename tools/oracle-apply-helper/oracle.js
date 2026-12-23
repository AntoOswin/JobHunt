globalThis.oracleJobPrefixes = {
  "https://eeho.fa.us2.oraclecloud.com": "/hcmUI/CandidateExperience/en/sites/jobsearch/job/",
  "https://careers.oracle.com": "/en/sites/jobsearch/job/",
};

globalThis.oracleJob = function oracleJob(address) {
  const url = new URL(address);
  const prefix = oracleJobPrefixes[url.origin];
  if (!prefix || !url.pathname.startsWith(prefix)) return null;
  const match = /^(\d+)(?:\/(apply)(?:\/[\w-]+)*)?\/?$/.exec(url.pathname.slice(prefix.length));
  return match ? {
    origin: url.origin, id: match[1], applying: Boolean(match[2]), emailScreen: /\/apply\/email\/?$/.test(url.pathname),
  } : null;
};

globalThis.oracleRaceChoices = [
  "American Indian or Alaska Native",
  "Asian",
  "Black or African American",
  "Native Hawaiian or other Pacific Islander",
  "White",
];

globalThis.oracleDisclosureOptions = {
  gender: ["Female", "Male", "Nonbinary", "Do not wish to disclose"],
  disability: [
    "Yes, I have a disability, or have had one in the past",
    "No, I do not have a disability and have not had one in the past",
    "I do not want to answer",
  ],
  veteran: [
    "I AM NOT A PROTECTED VETERAN",
    "I CHOOSE NOT TO SELF-IDENTIFY",
    "I IDENTIFY AS ONE OR MORE OF THE CLASSIFICATIONS OF PROTECTED VETERANS ABOVE",
  ],
};

globalThis.oracleEarliestDate = function oracleEarliestDate(today = new Date()) {
  const result = new Date(today.getTime());
  result.setDate(result.getDate() + 15);
  return result;
};

// A local unpacked install may seed a missing preference for one named applicant.
// A saved blank is an explicit opt-out. Never enable automation from this file.
globalThis.oracleSettings = async function oracleSettings() {
  const { settings = {} } = await chrome.storage.local.get("settings");
  if (settings.disability !== undefined || !settings.fullName?.trim()) return settings;
  try {
    const response = await fetch(chrome.runtime.getURL("applicant.local.json"));
    if (!response.ok) return settings;
    const local = await response.json();
    if (settings.fullName.trim().toLowerCase() === local.fullName?.trim().toLowerCase() &&
        oracleDisclosureOptions.disability.includes(local.disability)) {
      return { ...settings, disability: local.disability };
    }
  } catch {
    // Normal for installations without a local applicant file.
  }
  return settings;
};
