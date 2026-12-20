"""Parse official FOMC rate-history table; dated policy actions, NOT event studies."""
from datetime import date
from decimal import Decimal
from html.parser import HTMLParser
import re

SOURCE="https://www.federalreserve.gov/monetarypolicy/openmarket.htm"
MONTHS={v:i for i,v in enumerate("January February March April May June July August September October November December".split(),1)}


class RateTable(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.year=None;self.capture=None;self.buf=[];self.row=[];self.records=[]
    def handle_starttag(self,tag,attrs):
        if tag in {"h4","td"}:
            self.capture=tag;self.buf=[]
        if tag=="tr": self.row=[]
    def handle_data(self,data):
        if self.capture: self.buf.append(data)
    def handle_endtag(self,tag):
        if tag==self.capture:
            value=" ".join("".join(self.buf).split())
            if tag=="h4":
                self.year=int(value) if re.fullmatch(r"20\d{2}",value) else None
            else:self.row.append(value)
            self.capture=None
        if tag=="tr" and self.year and len(self.row)==4:
            day,up,down,level=self.row
            if re.fullmatch(r"[A-Za-z]+ \d{1,2}",day) and re.fullmatch(r"\d+",up) and re.fullmatch(r"\d+",down) and re.fullmatch(r"\d+(?:\.\d+)?(?:\s*[-–]\s*\d+(?:\.\d+)?)?",level):
                month,dd=day.split()
                try:
                    d=date(self.year,MONTHS[month],int(dd));increase,decrease=int(up),int(down)
                    values=[Decimal(x.strip()) for x in re.split("[-–]",level)]
                    if bool(increase)==bool(decrease) or max(increase,decrease)>500 or not 0<=min(values)<=max(values)<=25:
                        return
                except (KeyError,ValueError,ArithmeticError):return
                self.records.append(dict(id="fed-rate-"+d.isoformat(),date=d.isoformat(),change_bp=increase-decrease,
                  target_low_pct=float(values[0]),target_high_pct=float(values[-1]),source=SOURCE,
                  status="official_table_observation",date_semantics="date as listed by Fed; not assumed announcement timestamp"))


def parse(html,cutoff):
    parser=RateTable();parser.feed(html)
    rows={}
    for row in parser.records:
        if row["date"]>=cutoff:continue
        if row["id"] in rows and row!=rows[row["id"]]:raise ValueError("Conflicting historical rate row")
        rows[row["id"]]=row
    return sorted(rows.values(),key=lambda x:x["date"])


def retrieve(question,records):
    """Only historical Fed-specific requests. Exact year filter; never supply an unrelated date."""
    import chat_library
    words=chat_library._words(question)
    if not (words & {"fed","fomc","federal"}) or not any(w.startswith(("histor","dawn","przeszl","przyklad","analog")) for w in words) and not any(re.fullmatch(r"20\d{2}",w) for w in words):
        return []
    exact=set(re.findall(r"\b20\d{2}-\d{2}-\d{2}\b",question))
    if exact:return [r for r in records if r["date"] in exact][:3]
    years={w for w in words if re.fullmatch(r"20\d{2}",w)}
    matches=[r for r in records if not years or r["date"][:4] in years]
    return matches[-3:]
