from fieldbook.providers.sources import *
if __name__=="__main__":
    results=[POOL.submit(search_one,n,{**{name:card[2] for name,card in live_results.CARDS.items()},"Incidents":"adobe.com","Timeline":"example.org","Publisher":"nasa.gov","ChannelSummary":"UCBR8-60-B28hp2BmDPdntcQ","FirstSeen":"1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa","Channel":"UCBR8-60-B28hp2BmDPdntcQ","VideoArchive":"jNQXAC9IVRw","Wayback":"https://example.org/","Arquivo":"https://example.org/","Bitcoin":"1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa","Books":"climate","YouTube":"jNQXAC9IVRw","Station":"BBC Radio 1","Country":"Canada","Region":"California","Places":"Lahore","Companies":"Microsoft","Radio":"BBC","Vehicle":"5UXWX7C5XBA000000","Prices":"BTC-USD"}.get(n,"climate change"),"","climate") for n in SOURCES if n not in zip_access.PROVIDERS and n not in originals.PROVIDERS and n not in {"Comments","Regions","SpyFu","SharedCount","Moz"}]
    for f in results:
        x=f.result()
        print(x["provider"],len(x["rows"]),x.get("error",""),(x["rows"] or [{}])[0].get("title","")[:48].encode("ascii","replace"))
