import type { Mission } from "./mission.ts";
export const projectUrl = (key: string) =>
  "/api/v1/projects/" + encodeURIComponent(key);
export async function checked(response: Response) {
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const messages: Record<string, string> = {
      provider_timeout: "AI provider timed out. Try again or choose Local tools.",
      agent_timeout: "An agent timed out. Try again or choose Local tools.",
      rate_limited: "AI provider rate limit reached. Wait or choose Local tools.",
      provider_credentials: "AI provider credentials are missing or rejected. Check server configuration.",
      provider_model_unavailable: "The configured AI model is unavailable. Check its model ID.",
      provider_request_rejected: "The AI provider rejected the structured request. Check server logs.",
      provider_unavailable: "AI provider is temporarily unavailable. Try again or choose Local tools.",
      invalid_model_output: "AI output failed validation. Try a clearer brief or choose Local tools.",
      provider_error: "AI provider failed. Check the server logs.",
    };
    const detail = typeof body.detail === "string" ? body.detail : "";
    throw Error(messages[detail] ?? (detail || "Server request failed (" + response.status + ")"));
  }
  return response;
}
export async function serverFile(key: string, file: string) {
  const res = await checked(
    await fetch(projectUrl(key) + "/files/" + encodeURIComponent(file), {
      cache: "no-store",
    }),
  );
  const data = await res.blob();
  const hash = Array.from(
    new Uint8Array(
      await crypto.subtle.digest("SHA-256", await data.arrayBuffer()),
    ),
    (b) => b.toString(16).padStart(2, "0"),
  ).join("");
  if (hash !== res.headers.get("X-Artifact-SHA256"))
    throw Error("Artifact hash mismatch");
  return data;
}
export async function subscribe(
  key: string,
  receive: (next: Partial<Mission>) => void,
  signal: AbortSignal,
) {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      const res = await checked(
        await fetch(projectUrl(key) + "/stream", { signal, cache: "no-store" }),
      );
      if (
        !res.headers.get("content-type")?.includes("text/event-stream") ||
        !res.body
      )
        throw Error("Missing event stream");
      const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
      let buf = "",
        last = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += value;
        const parts = buf.replaceAll("\r\n", "\n").split("\n\n");
        buf = parts.pop()!;
        for (const part of parts)
          if (part.startsWith("data:")) {
            const event = JSON.parse(part.slice(5));
            if (event.key !== key || !Array.isArray(event.log))
              throw Error("Unexpected project");
            last = event.state;
            receive(event);
          }
      }
      if (!last || last === "Running" || last === "Planning")
        throw Error("Connection lost");
      return;
    } catch (error) {
      if (signal.aborted) return;
      if (attempt === 2) throw error;
      // Network reconnection only. No task events are synthesized here.
      await new Promise((resolve) => setTimeout(resolve, 500 * 2 ** attempt));
    }
  }
}
