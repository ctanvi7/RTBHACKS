import { replay, costs, steps, type Mission } from "./mission.ts";
import { serverFile } from "./server.ts";
const esc = (s: string) =>
  s.replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");
export function website(m: Mission) {
  const val = (i: number) =>
    esc(replay(m.log).rows.find((e) => e.id === i)?.info || "");
  return `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${esc(m.title)}</title><style>body{background:${m.palette === "midnight" ? "#183958" : "#173e36"};color:#fff8e9;font:17px/1.6 system-ui;max-width:710px;margin:auto;padding:6%}h1{font:clamp(35px,7vw,78px)/1 Georgia;color:${m.palette === "midnight" ? "#a3e6d0" : "#edc27e"};margin:.4em 0}p{white-space:pre-line}button,input{padding:14px;border:0;border-radius:10px;margin:5px 2px;max-width:90%}button{background:${m.palette === "midnight" ? "#a3e6d0" : "#edc27e"};cursor:pointer}</style><small>✳ COMMUNITY EVENT &nbsp; / &nbsp; ${m.people} PLACES</small><h1>${esc(m.title)}</h1><p>${val(2)}</p><h2>Programme</h2><p>${val(0)}</p><div><input aria-label="Name" required placeholder="Your name"><button onclick="if(this.previousElementSibling.reportValidity())this.parentElement.textContent='Registration preview complete. No details were sent or stored.'">Try registration →</button></div><small>Demo only · No submissions are saved.</small></html>`;
}
export function save(name: string, data: Blob | string | Uint8Array) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    data instanceof Blob ? data : new Blob([data as BlobPart]),
  );
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}
export async function deliver(m: Mission, file: string) {
  if (m.live) {
    save(file, await serverFile(m.key, file));
    return;
  }
  const results: Record<string, Uint8Array> = {};
  const add = (name: string, s: string) =>
    (results[name] = new TextEncoder().encode(s));
  const rows = costs(m),
    name = esc(m.title);
  add("index.html", website(m));
  add(
    "brand.svg",
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 400"><rect width="1000" height="400" rx="32" fill="${m.palette === "midnight" ? "#183958" : "#173e36"}"/><path fill="${m.palette === "midnight" ? "#a3e6d0" : "#edc27e"}" d="M500 42l21 55 56 17-56 16-21 56-21-56-56-16 56-17Z"/><text x="500" y="265" text-anchor="middle" fill="#fff8e9" font-size="${Math.min(57, 1400 / m.title.length)}">${name}</text><text x="500" y="327" text-anchor="middle" fill="${m.palette === "midnight" ? "#a3e6d0" : "#edc27e"}" font-size="22">COMMUNITY  •  ${m.people} GUESTS</text></svg>`,
  );
  if (file === "budget.xlsx" || file === "bundle.zip") {
    const X = await import("xlsx"),
      book = X.utils.book_new();
    const sheet = X.utils.aoa_to_sheet([
      [m.title, "INR"],
      ...rows.map((r) => [r.label, r.total]),
      ["Total", { t: "n", v: m.budget, f: "SUM(B2:B7)" }],
      ["Guests", m.people],
      ["Per guest", { t: "n", f: "B8/B9", v: m.budget / m.people }],
    ]);
    sheet["!cols"] = [{ wch: 48 }, { wch: 18 }];
    X.utils.book_append_sheet(book, sheet, "Budget");
    results["budget.xlsx"] = new Uint8Array(
      X.write(book, { type: "array", bookType: "xlsx" }),
    );
  }
  if (file === "report.docx" || file === "bundle.zip") {
    const { Document, Paragraph, Packer, HeadingLevel } = await import("docx");
    const content = [
      ["Event plan", m.goal],
      ["Constraints", m.people + " guests · ₹" + m.budget + "\n" + m.notes],
      ...replay(m.log).rows.map((e) => [steps[e.id], e.info]),
      [
        "Before launch",
        "Confirm date, venue, accessibility, prices and permissions. Activity ideas are suggestions without external source verification.",
      ],
    ];
    const doc = new Document({
      sections: [
        {
          children: [
            new Paragraph({ text: m.title, heading: HeadingLevel.TITLE }),
            ...content.flatMap(([h, s]) => [
              new Paragraph({ text: h, heading: HeadingLevel.HEADING_1 }),
              ...s.split("\n").map((t) => new Paragraph(t)),
            ]),
          ],
        },
      ],
    });
    results["report.docx"] = new Uint8Array(
      await (await Packer.toBlob(doc)).arrayBuffer(),
    );
  }
  if (file === "bundle.zip") {
    const { zipSync } = await import("fflate");
    save(file, zipSync(results));
  } else save(file, results[file]);
}
