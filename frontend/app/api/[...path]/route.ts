import { NextResponse } from "next/server";

const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";
const allowed = { health: true, capabilities: true, "patients/kamla-devi": true } as const;
const headers = { "Cache-Control": "no-store" };

export async function GET(_: Request, { params }: RouteContext<"/api/[...path]">) {
  const route = (await params).path.join("/");
  if (!Object.hasOwn(allowed, route)) {
    return NextResponse.json({ detail: "Not found" }, { status: 404, headers });
  }

  try {
    const response = await fetch(`${backend}/api/${route}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
    });
    if (response.ok) {
      return NextResponse.json(await response.json(), { headers });
    }
  } catch {
    // Transport failures and invalid upstream JSON share the same recovery action.
  }
  return NextResponse.json({ detail: "Demo service unavailable" }, { status: 503, headers });
}
