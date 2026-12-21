"""Optional local helper. The browser UI and its provider prompts are unchanged."""
import os
import sys
from queue import Empty, Queue
import re
from threading import Thread
import tkinter as tk
from tkinter import ttk
from urllib.error import HTTPError

from fieldbook.accounts import provider_keys as vault


LABELS = {"serpapi":"SerpApi", "youtube":"YouTube Data API v3", "courtlistener":"CourtListener"}
PROMPT = {
    "serpapi":"In Chrome, click the clipboard icon to the right of the eye.",
    "youtube":"Copy your YouTube-restricted API key in Google Cloud.",
    "courtlistener":"Copy your API token from your CourtListener profile.",
}


def verify_and_save(secret, group="serpapi"):
    field, = vault.GROUPS[group]
    if not vault.valid(secret) or len(secret)<20:
        return False, "The full credential did not paste. Copy the current value and try again."
    if group == "serpapi" and not re.fullmatch(r"[a-fA-F0-9]{64}", secret):
        return False, "The full key did not paste. Click the clipboard icon in SerpApi, then Paste here."
    if group != "serpapi" and re.fullmatch(r"[a-fA-F0-9]{64}",secret):
        return False, "This looks like a SerpApi key. Nothing sent. Copy the credential for this service."
    if (group=="youtube") != secret.startswith("AIza"):
        return False, "Check the credential type. Use the standard Google Cloud API key only for YouTube."
    if os.getenv(field, "").strip():
        return False, "Windows already supplies "+field+". Nothing was replaced."
    try:
        if group=="serpapi":
            from fieldbook.accounts.provider_setup import check_free_serpapi
            if not check_free_serpapi(secret):
                return False, "The account did not confirm free quota. No key saved. Check your SerpApi plan."
            note = "Free quota confirmed."
        else:
            from fieldbook.providers import zip_access
            source = zip_access.youtube if group == "youtube" else zip_access.court
            records = [r for r in source("climate",secret) if r.get("title") and r.get("url","").startswith("https://")]
            if not records:
                return False, "No cited results came back for climate. No credential saved. Check access."
            note = f"{len(records)} live results for climate. Refresh the Research Library to use this provider."
    except HTTPError as error:
        if error.code in (400,401):
            return False, "Check the current key or token for "+LABELS[group]+". No change saved."
        if error.code == 403:
            return False, "Check provider permissions or quota. For YouTube, enable the Data API in the key's project."
        return False, f"Provider check returned HTTP {error.code}. No change saved."
    except Exception:
        return False, "Could not check "+LABELS[group]+". Check connectivity and retry."
    try:
        vault.store(group, {field:secret})
        if vault.read(field) != secret:
            raise ValueError()
    except Exception:
        return False, "Windows could not verify the encrypted setting. Try using the Fieldbook Windows account."
    return True, "Saved. "+note


def main():
    group = sys.argv[1] if len(sys.argv)>1 else "serpapi"
    if group not in LABELS:
        sys.exit(2)
    label = LABELS[group]
    win = tk.Tk()
    win.title("Fieldbook - "+label+" key")
    win.resizable(False, False)
    outer = ttk.Frame(win, padding=22)
    outer.grid()
    ttk.Label(outer,text="Connect "+label,font=("Segoe UI",15,"bold")).grid(row=0,column=0,columnspan=2,sticky="w")
    ttk.Label(outer,text="1. "+PROMPT[group]+"\n2. Click Paste below, then Verify and save.",justify="left",padding=(0,12)).grid(row=1,column=0,columnspan=2,sticky="w")
    value = ttk.Entry(outer,show="*",width=47,exportselection=False)
    value.grid(row=2,column=0,sticky="ew",padx=(0,8))
    status = tk.StringVar(value="The key stays hidden. Verification uses the SerpApi account endpoint only." if group=="serpapi" else "Verify and save sends this credential to "+label+" for one public search for climate. This uses quota.")
    done = Queue()
    busy = False
    def paste():
        if busy:
            return
        value.delete(0,"end")
        value.focus_set()
        value.event_generate("<<Paste>>")
        status.set("Click Verify and save." if value.get() else "Nothing pasted. Copy the key in Chrome first.")
    def worker(key):
        done.put(verify_and_save(key,group))
    def finish():
        nonlocal busy
        try:
            success, note = done.get_nowait()
        except Empty:
            win.after(100,finish)
            return
        status.set(note)
        if not success:
            busy = False
            for control in (value, copy, save):
                control.configure(state="normal")
            value.focus_set()
        else:
            close.focus_set()
    def submit(event=None):
        nonlocal busy
        if busy:
            return
        secret = value.get().strip()
        value.delete(0,"end")
        busy = True
        for control in (value,copy,save):
            control.configure(state="disabled")
        status.set("Checking the key and free quota with SerpApi...")
        Thread(target=worker,args=(secret,),daemon=True).start()
        win.after(100,finish)
    copy = ttk.Button(outer,text="Paste",command=paste)
    copy.grid(row=2,column=1,sticky="ew")
    ttk.Label(outer,textvariable=status,wraplength=400,justify="left",padding=(0,12)).grid(row=3,column=0,columnspan=2,sticky="w")
    save = ttk.Button(outer,text="Verify and save",command=submit)
    save.grid(row=4,column=0,sticky="e",padx=(0,8))
    close = ttk.Button(outer,text="Close",command=win.destroy)
    close.grid(row=4,column=1,sticky="ew")
    value.bind("<Return>",submit)
    win.bind("<Escape>",lambda event:win.destroy())
    win.update_idletasks()
    win.geometry("+%d+%d" % (max(0,(win.winfo_screenwidth()-win.winfo_width())//2),max(0,(win.winfo_screenheight()-win.winfo_height())//2)))
    win.lift()
    value.focus_set()
    win.mainloop()


if __name__ == "__main__":
    main()

