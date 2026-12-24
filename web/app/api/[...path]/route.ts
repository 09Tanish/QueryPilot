import { NextRequest } from "next/server";

async function proxy(req: NextRequest) {
  const path = req.nextUrl.pathname;
  const headers = req.headers;
  if (
    !/^\/api\/[a-zA-Z0-9/]+$/.test(path) ||
    headers.get("x-querypilot") !== "1" ||
    headers.get("sec-fetch-site") === "cross-site"
  )
    return new Response(null, { status: 403 });
  const post = req.method === "POST";
  if (
    post &&
    (!headers.has("content-length") ||
      Number(headers.get("content-length")) > 65536)
  )
    return new Response(null, { status: 413 });
  const body = post ? await req.text() : undefined;
  if (body && Buffer.byteLength(body) > 65536)
    return new Response(null, { status: 413 });
  try {
    const res = await fetch(
      (process.env.QP_API || "http://127.0.0.1:8000") + path,
      {
        method: req.method,
        headers: {
          "content-type": "application/json",
          "x-querypilot": "1",
          cookie: "qp_session=" + (req.cookies.get("qp_session")?.value ?? ""),
        },
        body,
        cache: "no-store",
        redirect: "error",
        signal: AbortSignal.timeout(35000),
      },
    );
    const out = new Headers({
      "content-type": "application/json",
      "cache-control": "no-store",
    });
    for (const c of res.headers.getSetCookie()) out.append("set-cookie", c);
    return new Response(res.body, { status: res.status, headers: out });
  } catch {
    return Response.json(
      { detail: "API unavailable. Check the QueryPilot service." },
      { status: 503 },
    );
  }
}
export { proxy as GET, proxy as POST };
