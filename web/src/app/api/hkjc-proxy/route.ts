import { NextResponse } from "next/server";

export const preferredRegion = "hkg1";

const HKJC_GRAPHQL = "https://info.cld.hkjc.com/graphql/base/";

export async function POST(req: Request) {
  const body = await req.text();
  const res = await fetch(HKJC_GRAPHQL, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body,
    cache: "no-store",
  });
  return new NextResponse(await res.text(), {
    status: res.status,
    headers: { "Content-Type": "application/json" },
  });
}
