"""One-time helper (run on any computer with a browser):
   python scripts/get_google_refresh_token.py CLIENT_ID CLIENT_SECRET mail|youtube
Opens Google sign-in; prints a refresh token to paste into GitHub Secrets.
Sign in as the approval mailbox account for "mail", and as the Loop Click Repeat channel owner
(choose the brand channel) for "youtube". The OAuth app must be "In production"."""
import http.server, sys, urllib.parse, webbrowser, requests

SCOPES = {
    "mail": "https://www.googleapis.com/auth/gmail.send https://www.googleapis.com/auth/gmail.readonly "
            "https://www.googleapis.com/auth/drive.file",
    "youtube": "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly",
}
cid, secret, which = sys.argv[1], sys.argv[2], sys.argv[3]
redirect = "http://127.0.0.1:8765/"
url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
    "client_id": cid, "redirect_uri": redirect, "response_type": "code", "scope": SCOPES[which],
    "access_type": "offline", "prompt": "consent"})
code = {}


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        code.update(urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query))
        self.send_response(200); self.end_headers(); self.wfile.write(b"Done - you can close this tab.")

    def log_message(self, *a):
        pass


webbrowser.open(url)
print("If no browser opened, visit:\n", url)
http.server.HTTPServer(("127.0.0.1", 8765), H).handle_request()
r = requests.post("https://oauth2.googleapis.com/token", data={
    "code": code["code"][0], "client_id": cid, "client_secret": secret,
    "redirect_uri": redirect, "grant_type": "authorization_code"}).json()
print("\nREFRESH TOKEN (store as GOOGLE_REFRESH_TOKEN_%s):\n%s" % (which.upper(), r.get("refresh_token", r)))
