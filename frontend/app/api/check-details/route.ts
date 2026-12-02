import { forwardToBackend } from "../../lib/backend";

// Saves the payee, mailing address and organization that go on every check request
export async function PUT(request: Request) {
    return forwardToBackend("/check-details", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: await request.text()
    });
}
