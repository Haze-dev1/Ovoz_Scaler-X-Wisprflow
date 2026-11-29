import { NextResponse } from "next/server";

const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";
const checkInPath = /^check-ins\/[a-f0-9]{32}$/;
const checkInPostPath = /^check-ins\/[a-f0-9]{32}\/(events|dialogue)$/;
const followUpPostPath = /^(incidents\/[a-f0-9]{32}\/(acknowledge|resolve)|tasks\/[a-f0-9]{32}\/complete)$/;
const headers = { "Cache-Control": "no-store" };

async function proxy(request: Request, { params }: RouteContext<"/api/[...path]">) {
  const path = (await params).path;
  const route = path.join("/");
  const post = request.method === "POST";
  const liveRoute = /^live\/eigi\/(readiness|follow-up|attempts\/[a-f0-9]{32}(?:\/(?:dispatch|reconcile|telegram))?|incidents\/[a-f0-9]{32}\/(?:acknowledge|resolve)|tasks\/[a-f0-9]{32}\/complete)$/;
  const live = liveRoute.test(route);
  const telegramDemo = post && /^demo\/telegram\/[a-f0-9]{32}$/.test(route);
  // Standalone Next.js uses its container port in request.url; compare the external host instead.
  const publicOrigin = `${request.headers.get("x-forwarded-proto") ?? new URL(request.url).protocol.slice(0, -1)}://${request.headers.get("host")}`;
  if (telegramDemo && request.headers.get("origin") !== publicOrigin) {
    return NextResponse.json({ detail: "Open the demo page to send a sample" }, { status: 403, headers });
  }
  const allowed = live || telegramDemo || (post
    ? route === "check-ins" || (path.length === 3 && (checkInPostPath.test(route) || followUpPostPath.test(route)))
    : route === "health" || route === "capabilities" || route === "tasks" || route === "incidents" ||
      (path.length === 2 && route === "patients/kamla-devi") ||
      route === "check-ins" || (path.length === 2 && checkInPath.test(route)));
  if (!allowed) {
    return NextResponse.json({ detail: "Not found" }, { status: 404, headers });
  }
  const upstreamHeaders = new Headers();
  if (live) {
    const authorization = request.headers.get("authorization");
    if (!authorization || authorization.length > 512) {
      return NextResponse.json({ detail: "Operator authentication required" }, { status: 401, headers });
    }
    upstreamHeaders.set("authorization", authorization);
  }
  if (post) {
    const contentType = request.headers.get("content-type");
    if (contentType?.split(";")[0].trim().toLowerCase() !== "application/json") {
      return NextResponse.json({ detail: "Expected application/json" }, { status: 415, headers });
    }
    upstreamHeaders.set("content-type", contentType);
    const key = request.headers.get("idempotency-key");
    if (key !== null) upstreamHeaders.set("idempotency-key", key);
  }

  try {
    const response = await fetch(`${backend}/api/${route}${new URL(request.url).search}`, {
      method: request.method,
      headers: upstreamHeaders,
      body: post ? await request.text() : undefined,
      cache: "no-store",
      signal: AbortSignal.timeout(live || telegramDemo ? 20000 : 3000),
    });
    if (response.ok || [400, 401, 403, 404, 409, 422, 429, 502, 503].includes(response.status)) {
      return NextResponse.json(await response.json(), { status: response.status, headers });
    }
  } catch {
    // Transport failures and invalid upstream JSON share the same recovery action.
  }
  return NextResponse.json({ detail: "Demo service unavailable" }, { status: 503, headers });
}

export const GET = proxy;
export const POST = proxy;
