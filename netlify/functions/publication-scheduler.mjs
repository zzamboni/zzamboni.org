// Netlify supplies the deployment context; never trust a request to choose a target.
const SITE_ID = "e5ae9eeb-01ec-4b37-90ad-2f4b3877a7d6";
const DISPATCH_URL = "https://api.github.com/repos/zzamboni/zzamboni.org/actions/workflows/scheduled-publication.yml/dispatches";

export const config = {
  schedule: "7,22,37,52 * * * *",
};

export default async function handler(_request, context) {
  console.log("Publication scheduler invoked");
  if (context?.site?.id !== SITE_ID || context?.deploy?.context !== "production" || context?.deploy?.published !== true) {
    console.log("Skipping: not the published production deployment of zzamboni.org");
    return;
  }
  if (process.env.PUBLICATION_CRON_ENABLED !== "true") {
    console.log("Skipping: publication scheduler disabled");
    return;
  }
  const token = process.env.PUBLICATION_GITHUB_TOKEN;
  if (!token?.trim()) {
    throw new Error("PUBLICATION_GITHUB_TOKEN is missing");
  }
  const dryRun = process.env.PUBLICATION_CRON_DRY_RUN !== "false";
  console.log(`Dispatching publication workflow (dry_run=${dryRun})`);
  let response;
  try {
    response = await fetch(DISPATCH_URL, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: "application/vnd.github+json",
        "Content-Type": "application/json",
        "X-GitHub-Api-Version": "2026-03-10",
      },
      body: JSON.stringify({ ref: "main", inputs: { dry_run: dryRun } }),
      redirect: "error",
      signal: AbortSignal.timeout(15000),
    });
  } catch {
    // No automatic retry: a timed-out POST might already have been accepted.
    throw new Error("GitHub dispatch request failed or timed out; check Actions before retrying");
  }
  if (!response.ok) {
    throw new Error(`GitHub dispatch rejected (HTTP ${response.status})`);
  }
  if (response.status === 200) {
    const details = await response.json().catch(() => null);
    if (Number.isSafeInteger(details?.workflow_run_id) && details.workflow_run_id > 0) {
      console.log(`GitHub accepted dispatch: https://github.com/zzamboni/zzamboni.org/actions/runs/${details.workflow_run_id}`);
      return;
    }
  }
  // Never retry an accepted dispatch just because run details are unavailable.
  console.log(`GitHub accepted dispatch (HTTP ${response.status}); run ID unavailable`);
}
