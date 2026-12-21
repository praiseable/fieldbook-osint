import asyncio, io
from fieldbook.server import file,Image
from pypdf import PdfWriter
class Sample:
    def __init__(self,b): self.b=b
    async def body(self): return self.b
def run(b): return asyncio.run(file(Sample(b)))
def test():
    r=run(b'<html><title>News</title><link rel="canonical" href="https://example.org/story"><script>hidden</script><a href="/a">Source</a></html>')
    assert r['URLs']==['https://example.org/a'] and r['excerpt']=='Source' and r['title']=='News'
    buf=io.BytesIO()
    Image.new('RGB',(45,60)).save(buf,format="PNG")
    assert run(buf.getvalue())['width']==45
    doc=PdfWriter()
    doc.add_blank_page(width=300,height=300)
    doc.add_metadata({'/Title':'Test'})
    buf=io.BytesIO()
    doc.write(buf)
    assert run(buf.getvalue())['metadata']['/Title']=='Test'
    print('HTML, PNG and PDF passed')
if __name__=='__main__': test()
