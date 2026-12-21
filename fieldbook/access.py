"""Local browser pairing. Only the Windows user running Fieldbook can open the challenge."""
import base64
from ctypes import Structure, byref, c_ulong, c_void_p, cast, create_string_buffer, string_at, windll, WinError
import hashlib
import secrets
import time
import json
import sys
import webbrowser
from urllib.request import build_opener, ProxyHandler

class Blob(Structure):
    _fields_ = [("length",c_ulong), ("data",c_void_p)]


def dpapi(raw, decrypt=False):
    source=create_string_buffer(raw)
    data=Blob(len(raw),cast(source,c_void_p))
    target=Blob()
    api=windll.crypt32.CryptUnprotectData if decrypt else windll.crypt32.CryptProtectData
    if not api(byref(data),None,None,None,None,1,byref(target)):
        raise WinError()
    try:
        return string_at(target.data,target.length)
    finally:
        windll.kernel32.LocalFree(c_void_p(target.data))


def code_for(port):
    client=build_opener(ProxyHandler({}))
    with client.open(f"http://127.0.0.1:{port}/access/challenge",timeout=3) as r:
        encrypted=json.load(r)["ticket"]
    text=dpapi(base64.b64decode(encrypted),True).decode("ascii")
    prefix=f"Fieldbook-{port}:"
    if not text.startswith(prefix):
        raise ValueError("Unexpected pairing response")
    return text[len(prefix):]


VIEWS = {"desk": "/", "library": "/?library=Search", "tools": "/?library=Search", "monitor": "/monitor"}

def launch(port=8765,show=True,view="desk"):
    path=VIEWS.get(view,"/")
    code=code_for(port)
    if show:
        print("To unlock a different browser, enter this single-use code within 3 minutes:",code,flush=True)
    webbrowser.open(f"http://127.0.0.1:{port}{path}#pair={code}")


def install(app, port):
    from fastapi import HTTPException, Request, Response
    from pydantic import BaseModel,Field
    from collections import deque
    sessions={}
    tickets={}
    attempts=deque()
    cookie=f"fieldbook_{port}"
    def expire():
        now=time.monotonic()
        for mapping in (sessions,tickets):
            for key in list(mapping):
                if now>=mapping[key]:del mapping[key]

    class AccessCode(BaseModel):
        code:str=Field(pattern="^[A-Za-z0-9]{12}$")

    @app.get("/access/challenge")
    async def challenge():
        expire()
        if len(tickets)>=32:
            raise HTTPException(429,"Too many pending codes")
        code=secrets.token_hex(6).upper()
        tickets[code]=time.monotonic()+180
        return {"ticket":base64.b64encode(dpapi(f"Fieldbook-{port}:{code}".encode())).decode()}

    @app.post("/access/open")
    async def unlock(data:AccessCode,response:Response):
        expire()
        now=time.monotonic()
        while attempts and attempts[0]<now-60: attempts.popleft()
        if len(attempts)>=10: raise HTTPException(429,"Wait one minute before retrying")
        if tickets.pop(data.code.upper(),None) is None:
            attempts.append(now)
            raise HTTPException(403,"Code expired or incorrect")
        token=secrets.token_urlsafe(32)
        sessions[token]=now+43200
        response.set_cookie(cookie,token,max_age=43200,httponly=True,samesite="strict")
        return True

    @app.post("/access/lock")
    async def lock(request:Request,response:Response):
        sessions.pop(request.cookies.get(cookie),None)
        response.delete_cookie(cookie)
        return True

    def authorized(request):
        expire()
        return request.cookies.get(cookie) in sessions
    return authorized


if __name__=="__main__":
    port=int(sys.argv[1]) if len(sys.argv)>1 else 8765
    if "--code" in sys.argv:
        print(code_for(port))
    else:
        launch(port,view=sys.argv[2] if len(sys.argv)>2 else "desk")
