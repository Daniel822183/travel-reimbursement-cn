"""Half-A4 Chinese travel reimbursement form. All measurements are in points."""
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
import re
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

def render(path, data):
    """Write one portrait A4 sheet. The form fits entirely above the halfway mark."""
    import io
    import pymupdf
    heading = label_font = regular = sans = "ClaimCJK"
    if heading not in pdfmetrics.getRegisteredFontNames():
        source = pymupdf.Font("china-s")
        pdfmetrics.registerFont(TTFont(heading, io.BytesIO(source.buffer)))
    coverage = pdfmetrics.getFont(heading).face.charToGlyph
    c=Canvas(str(path),pagesize=A4,pageCompression=1)
    c.setTitle('差旅费报销单')
    c.setAuthor('')
    c.setCreator('Travel Reimbursement CN')
    W,H=A4
    widths=[46,62,46,42,23,45,37,42,42,39,23,46,55]
    left=(W-sum(widths))/2
    right=W-left
    bounds=[left+sum(widths[:i]) for i in range(len(widths)+1)]
    c.setFillGray(0)
    c.setStrokeGray(0)
    c.setLineCap(0)
    c.setLineJoin(0)
    def text(x0,y0,x1,y1,s,font=label_font,size=10,align='center',pad=3):
        if s is None or s=='': return
        lines=str(s).split('\n')
        maxwidth=max(pdfmetrics.stringWidth(a,font,size) for a in lines)
        size=min(size,size*(x1-x0-2*pad)/max(maxwidth,.001),
                 (y1-y0-2)/(1+1.33*(len(lines)-1)))
        if size < 5:
            raise ValueError("单元格内容过长，请缩短文字或分单打印")
        for i,ln in enumerate(lines):
            if font == heading and any(not coverage.get(ord(ch)) for ch in ln):
                raise ValueError("报销单包含内置字体不支持的字符，请改用离线网页并核对预览")
            cy=(y0+y1)/2+(i-(len(lines)-1)/2)*size*1.33
            baseline=H-cy-size*(.342 if font.startswith('Helvetica') else .354)
            c.setFont(font,size)
            if align=='left': c.drawString(x0+pad,baseline,ln)
            elif align=='right': c.drawRightString(x1-pad,baseline,ln)
            else: c.drawCentredString((x0+x1)/2,baseline,ln)
    def line(xa,ya,xb,yb,w=.5):
        c.setLineWidth(w)
        c.line(xa,H-ya,xb,H-yb)
    def field(key):
        v=data.get(key)
        return '' if v is None else str(v).strip()
    def decimal(key):
        return Decimal(field(key).replace(',','') or '0')
    def currency(v):
        return format(v.quantize(Decimal('0.01'),rounding=ROUND_HALF_UP),',.2f')
    def fmt(key): return currency(decimal(key)) if field(key) else ''
    def date(key,year=True):
        if not field(key): return ''
        val=datetime.strptime(field(key),'%Y-%m-%d')
        return (f'{val.year} 年 ' if year else '')+f'{val.month} 月 {val.day} 日'
    allowance=decimal('rate')*decimal('days')
    invoices=sum((decimal(k) for k in ['transport','hotel','local','postage','other']),Decimal(0))
    total=invoices+allowance
    # Formal heading with a traditional double rule.
    mid=W/2
    for i,g in enumerate('差旅费报销单'):
        x=mid+(i-2.5)*25
        text(x-12,18,x+12,42,g,heading,19.8,pad=0)
    line(mid-78,44,mid+78,44,.77)
    line(mid-78,46,mid+78,46,.36)
    text(left,50,left+31,74,'部 门',size=10.5,align='left',pad=0)
    text(left+32,48,left+151,68,field('department'),size=10)
    line(left+32,68,left+151,68,.45)
    text(mid-87,50,mid+87,74,date('issued') or '      年       月       日',regular,10.8)
    text(right-126,50,right-99,74,'字第',size=10)
    line(right-96,68,right-17,68,.45)
    text(right-14,50,right,74,'号',size=10,pad=0)
    # Header metadata.
    top,a,b,s,d,e,f,g,h,j=76,104,132,153,174,219,241,263,288,320
    c.setFillGray(.954)
    c.rect(left,H-d,right-left,d-b,fill=1,stroke=0)
    c.setFillGray(0)
    for y in [a,b,d,e,f,g,h]:
        line(left,y,right,y,.68 if y in [b,d,g,h] else .45)
    info=[0,54,138,178,239,297,426,468,sum(widths)]
    for i in info[1:-1]:
        line(left+i,top,left+i,a)
    for k,val in enumerate(['出差人',field('name'),'职 别',field('position'),'出差事由',field('reason'),'附 件',
                             (field('count') or '      ')+'  张']):
        text(left+info[k], top, left+info[k+1], a, val, label_font if k%2==0 else sans, 10 if k%2==0 else 10.6)
    for i in [54,353,426]:
        line(left+i,a,left+i,b)
    text(left,a,left+54,b,'出差日期')
    text(left+54,a,left+353,b,(date('start') or '    年   月   日') + '   至   ' +
         (date('end') or '    年   月   日') + '     共 '+(field('days') or '   ')+' 天',sans,10.1)
    text(left+353,a,left+426,b,'借款金额')
    text(left+426,a,right,b,'元',regular,9.5,'right',8)
    # Expense breakdown. Keep two additional rows for handwritten corrections.
    for i in range(1,len(widths)):
        line(bounds[i],s if i in (4,8,10,11) else b,bounds[i],g)
    for u,v,title,subtitles in [(3,5,'住宿费',['金额','天数']),(7,9,'其他',['用途','金额']),
                                 (9,12,'出差津贴',['标准','天数','金额'])]:
        line(bounds[u],s,bounds[v],s,.43)
        text(bounds[u],b,bounds[v],s,title,size=9.9)
        for k,st in enumerate(subtitles,u):
            text(bounds[k],s,bounds[k+1],d,st,size=9,pad=1.5)
    for k,st in [(0,'起讫日期'),(1,'起讫地点'),(2,'车船费'),(5,'市内交通'),(6,'邮电费'),(12,'合计金额')]:
        text(bounds[k],b,bounds[k+1],d,st,size=9.6,pad=1.3)
    when='\n至\n'.join(v for v in [date('start',False), date('end',False)] if v)
    route=field('route')
    if '\n' not in route and pdfmetrics.stringWidth(route,sans,9.8)>widths[1]-5:
        stops=re.split(r'\s*(?:→|—+|至|－|-+)\s*',route)
        if len(stops)==2: route='\n至\n'.join(stops)
        elif len(stops)==3: route=stops[0]+'\n至 '+stops[1]+'\n至 '+stops[2]
        elif len(stops)>3: route='\n'.join('—'.join(stops[n:n+2]) for n in range(0,len(stops),2))
    if route.endswith('往返') and '\n' in route:
        route = route[:-2].rstrip().replace('\n至\n','\n至') + '\n往返'
    row=[when,route,fmt('transport'),fmt('hotel'),field('nights'),fmt('local'),fmt('postage'),
         field('other_label'),fmt('other'),fmt('rate'),field('days'),
         currency(allowance) if field('rate') and field('days') else '',currency(total)]
    for k,v in enumerate(row):
        if k in [0,1,7]:
            text(bounds[k],d,bounds[k+1],e,v,sans,9.1 if k==0 else 9.7,pad=2.5)
        else:
            text(bounds[k],d,bounds[k+1],e,v,'Helvetica-Bold' if k==12 else 'Helvetica',
                 10.5 if k!=9 else 9.8,pad=2.5)
    line(left+54,g,left+54,h)
    text(left,g,left+54,h,'备 注')
    text(left+54,g,right-71,h,field('note'),sans,9.6,'left',8)
    text(right-71,g,right,h,'金额单位  元',regular,8.6,'right',7)
    line(left+127,h,left+127,j,.5)
    line(left+394,h,left+394,j,.5)
    text(left,h,left+127,j,'报销金额合计（大写）',label_font,10.2)
    text(left+127,h,left+394,j,field('upper'),label_font,11.8,'left',11)
    text(left+394,h,left+418,j,'¥', 'Helvetica-Bold',13.3,pad=1)
    text(left+418,h,right,j,currency(total),'Helvetica-Bold',14,'right',10)
    c.setLineWidth(.97)
    c.rect(left,H-j,right-left,j-top,fill=0,stroke=1)
    # Three signature blocks, with space to sign on paper.
    for col,pair in enumerate([('总 经 理','主管经理'),('部门主管','财 务 部'),('出    纳','领 款 人')]):
        x=left+col*192
        for ri,label in enumerate(pair):
            cy=342+ri*31
            text(x,cy-10,x+46,cy+10,label,label_font,10.4,'left',0)
            line(x+47,cy+7,x+156,cy+7,.4)
    if data.get('demo'):
        text(left,382,right,400,'虚构示例 · 仅供试用',size=9)
    c.showPage()
    c.save()
