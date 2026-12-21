// Scriptable • zzamboni.org • medium or large widget
const endpoint = "https://zzamboni.org/scheduled.json"
const fm = FileManager.local()
const cache = fm.joinPath(fm.documentsDirectory(), "zzamboni-schedule.json")
const zurich = "Europe/Zurich"
const localZone = Intl.DateTimeFormat().resolvedOptions().timeZone

function stamp(date, zone) {
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: zone, day: "numeric", month: "short",
    hour: "2-digit", minute: "2-digit", hour12: false
  }).format(date)
}

function timing(post, now) {
  const date = new Date(post.publishDate)
  const minutes = Math.ceil((date - now) / 60000)
  const wait = minutes < 60 ? minutes + "m" :
    minutes < 1440 ? Math.ceil(minutes / 60) + "h" : Math.floor(minutes / 1440) + "d"
  const local = stamp(date, localZone)
  const home = stamp(date, zurich)
  return home + " ZRH" + (local !== home ? " · " + local + " local" : "") + " · in " + wait
}

async function readQueue() {
  try {
    const req = new Request(endpoint)
    req.timeoutInterval = 10
    const data = await req.loadJSON()
    if (!Array.isArray(data.posts) || !Number.isFinite(Date.parse(data.generated)))
      throw Error("Invalid schedule")
    try { fm.writeString(cache, JSON.stringify(data)) } catch (_) {}
    return data
  } catch (_) {
    try {
      const saved = JSON.parse(fm.readString(cache))
      if (!Array.isArray(saved.posts) || !Number.isFinite(Date.parse(saved.generated)))
        throw Error("Invalid cached schedule")
      return { ...saved, cached: true }
    }
    catch (_) { return { posts: [], unavailable: true } }
  }
}

const data = await readQueue()
const now = Date.now()
const posts = data.posts.filter(p => Date.parse(p.publishDate) > now)
const status = data.unavailable ? "Schedule unavailable" :
  (data.cached ? "Offline copy" : "Built") + " · " + stamp(new Date(data.generated), localZone)
const empty = data.unavailable ? "Try again later" : "No upcoming posts"
const preview = p => "https://draft-zzamboni.netlify.app/" + p.permalink.replace(/^\/+/, "")

if (config.runsInWidget) {
  const w = new ListWidget()
  w.backgroundColor = new Color("#102235")
  w.setPadding(12, 15, 12, 15)
  w.url = URLScheme.forRunningScript()
  function line(parent, value, font, color) {
    const t = parent.addText(value)
    t.font = font
    t.textColor = new Color(color)
    t.lineLimit = 1
    t.minimumScaleFactor = 0.8
  }
  line(w, data.unavailable ? "Unavailable" : "Scheduled · " + posts.length,
       Font.boldSystemFont(15), "#75E1D2")
  const limit = config.widgetFamily === "large" ? 7 : config.widgetFamily === "small" ? 1 : 3
  if (!posts.length) {
    w.addSpacer()
    line(w, empty, Font.systemFont(13), "#FFFFFF")
  }
  for (const post of posts.slice(0, limit)) {
    w.addSpacer(5)
    const row = w.addStack()
    row.layoutVertically()
    row.url = preview(post)
    line(row, post.title, Font.semiboldSystemFont(13), "#FFFFFF")
    const soon = Date.parse(post.publishDate) - now < 86400000
    line(row, timing(post, now), Font.systemFont(11), soon ? "#FFCB78" : "#B7CEE5")
  }
  w.addSpacer()
  line(w, status, Font.systemFont(10), "#A0B6CA")
  w.refreshAfterDate = new Date(now + 15 * 60000)
  Script.setWidget(w)
} else {
  const table = new UITable()
  table.showSeparators = true
  const header = new UITableRow()
  header.isHeader = true
  header.addText(posts.length ? "Scheduled · " + posts.length : empty, status)
  table.addRow(header)
  for (const post of posts) {
    const row = new UITableRow()
    row.height = 90
    row.addText(post.title, timing(post, now))
    row.onSelect = () => Safari.open(preview(post))
    table.addRow(row)
  }
  await table.present()
}
Script.complete()
