import os
import base64
import re
import secrets
from pathlib import Path
from urllib.parse import urlsplit
import httpx
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Supplylane · Business orders", layout="wide")
st.markdown("""<style>
[data-testid="stMainBlockContainer"]{padding:0;max-width:100%}
[data-testid="stHeader"]{display:none}
</style>""",unsafe_allow_html=True)

ROOT = Path(__file__).resolve().parent
ORIGIN = "https://supplylane.internal"


@st.cache_resource
def startup():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE","portal.settings")
    os.environ.setdefault("SUPPLYLANE_SECRET",secrets.token_urlsafe(64))
    from portal.wsgi import application
    from django.core.management import call_command
    from shop.models import User, Profile
    call_command("migrate",interactive=False,verbosity=0)
    call_command("seed_shop")
    password = os.getenv("SUPPLYLANE_ADMIN_PASSWORD")
    if password and len(password)>=16:
        if not User.objects.filter(is_superuser=True).exists():
            u = User.objects.create_superuser("owner",password=password)
            Profile.objects.create(user=u,role="Super Admin")
    return application


app = startup()
from django.db import connections
view = components.declare_component("portal", path=str(ROOT/"component"))
state = st.session_state
if "browser" not in state:
    state.browser = httpx.Client(transport=httpx.WSGITransport(app=app), base_url=ORIGIN,
                                headers={"Origin":ORIGIN,"Referer":ORIGIN+"/"})
    state.version = 0
    state.attachment = None


def navigate(path,method="GET",data=None,upload=None):
    parsed = urlsplit(path)
    if parsed.scheme or parsed.netloc or not path.startswith("/") or "\\" in path:
        raise ValueError("Invalid route")
    # Requests never leave the process. Each Streamlit session has its own cookie jar.
    client = state.browser
    files = None
    if upload:
        raw = base64.b64decode(upload["content"],validate=True)
        if len(raw)>5*1024*1024:
            raise ValueError("Maximum file size is 5 MB.")
        files = {upload["key"]:(Path(upload["name"]).name,raw,upload["mime"])}
    response = client.request(method, ORIGIN+path, data=data,files=files,follow_redirects=True)
    if response.status_code!=200:
        state.error = f"Request refused ({response.status_code}). Refresh the page or sign in again."
        return
    if "text/html" not in response.headers.get("content-type",""):
        disposition=response.headers.get("content-disposition","")
        filename=re.search(r'filename="([^"]+)"', disposition)
        state.attachment = dict(name=filename[1] if filename else "download",content=base64.b64encode(response.content).decode())
        return
    html = response.text
    def image(match):
        source=match[1]
        if source=="qr/":
            source=response.url.path+source
        result=client.get(source)
        if not result.is_success:
            return 'src=""'
        encoded=base64.b64encode(result.content).decode()
        return f'src="data:image/png;base64,{encoded}"'
    state.page=re.sub(r'src="(qr/|/image/[0-9]+/)"',image,html)
    state.path=response.url.raw_path.decode()


try:
    if "page" not in state:
        navigate("/login/")
    event=view(html=state.page,route=state.path,version=state.version,
               attachment=state.attachment,error=state.get("error"),key="supplylane",default=None)
    if event and event.get("version")==state.version:
        state.version+=1
        state.attachment=None
        state.error=None
        try:
            navigate(event["path"],"POST" if event.get("post") else "GET",
                     event.get("data"),event.get("file"))
        except (ValueError,KeyError):
            state.error="Check your form and file size and try again."
        st.rerun()
finally:
    connections.close_all()
