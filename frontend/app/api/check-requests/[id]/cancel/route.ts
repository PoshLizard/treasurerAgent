import { forwardToBackend } from "../../../../lib/backend";

export async function POST(_request: Request, { params }: RouteContext<"/api/check-requests/[id]/cancel">) {
    const { id } = await params;
    return forwardToBackend(`/check-requests/${encodeURIComponent(id)}/cancel`, { method: "POST" });
}
