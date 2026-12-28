import { NextResponse } from "next/server";

export const preferredRegion = "hkg1";

const HKJC_GRAPHQL = "https://info.cld.hkjc.com/graphql/base/";

export async function POST(req: Request) {
  let payload: unknown;
  try {
    payload = await req.json();
  } catch {
    return NextResponse.json({ error: "Invalid JSON" }, { status: 400 });
  }
  if (!payload || typeof payload !== "object" || typeof (payload as { query?: unknown }).query !== "string") {
    return NextResponse.json({ error: "Missing GraphQL query" }, { status: 400 });
  }

  try {
    const res = await fetch(HKJC_GRAPHQL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      cache: "no-store",
      signal: AbortSignal.timeout(20_000),
    });
    return new NextResponse(await res.text(), {
      status: res.status,
      headers: { "Content-Type": "application/json" },
    });
  } catch {
    return NextResponse.json({ error: "Upstream HKJC request failed" }, { status: 502 });
  }
}
