"""Daily metadata sync. Python 3.10+, requests. No patient records or article text stored."""
from pathlib import Path
import datetime as dt, time, re, json, sys, os, sqlite3, traceback, subprocess, shutil
import xml.etree.ElementTree as ET
import requests
ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
for d in ('cache','data'): Path(d).mkdir(exist_ok=True)
DB=sqlite3.connect('cache/atlas.db',timeout=20)
DB.executescript('CREATE TABLE IF NOT EXISTS rec(id TEXT PRIMARY KEY,body TEXT NOT NULL);CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL);')
def meta(k): return (DB.execute('SELECT v FROM meta WHERE k=?',(k,)).fetchone() or [''])[0]
def setmeta(k,v): DB.execute('INSERT OR REPLACE INTO meta VALUES (?,?)',(k,v))
def dump(v): return json.dumps(v,ensure_ascii=False,separators=(',',':'))
def write(path,s):
 file=Path(path); tmp=file.with_suffix('.tmp')
 tmp.write_text(s,encoding='utf8'); tmp.replace(file)
def log(*s):
 t=dt.datetime.now().isoformat(timespec='seconds')+' '+' '.join(map(str,s))
 print(t,flush=True)
 with open('cache/sync.log','a',encoding='utf8') as f:f.write(t+'\n')
BASE='https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
TRIAL='https://clinicaltrials.gov/api/v2/'
terms=['fecal microbiota transplantation','faecal microbiota transplantation','fecal microbiota transplant','faecal microbiota transplant','fecal microbial transplantation','faecal microbial transplantation','fecal microbiome transplantation','faecal microbiome transplantation','fecal transplantation','faecal transplantation','fecal transplant','faecal transplant','washed microbiota transplantation','intestinal microbiota transplantation','gut microbiota transplantation','fecal transfer','faecal transfer','fecal microbiota transfer','faecal microbiota transfer']
Q='("Fecal Microbiota Transplantation"[mh] OR '+' OR '.join('"'+v+'"[tiab]' for v in terms)+' OR (FMT[tiab] AND (microbiota[tiab] OR microbiome[tiab] OR fecal[tiab] OR faecal[tiab])))'
focus='43008558 30644982 41606121 42309058 30897248 36037770 39423480 32419454'.split()
session=requests.Session()
def req(endpoint,**params):
 for i in range(5):
  try:
   if endpoint.startswith(BASE):
    time.sleep(.42);params.update(db='pubmed',tool='FMTAtlasResearch')
   res=session.get(endpoint,params=params,timeout=(12,55)); res.raise_for_status()
   if 'efetch' in endpoint: return ET.fromstring(res.content)
   return res.json()
  except Exception as e:
   log('Retry',endpoint,str(e)[:100])
   if i==4:raise
   time.sleep(2**i*2)
def txt(o,k):
 a=o.find(k)
 return ' '.join(''.join(a.itertext()).split()) if a is not None else ''
def date(o):
 if o is None:return ''
 y=txt(o,'Year') or txt(o,'MedlineDate')[:4]
 if not re.fullmatch(r'\d{4}',y):return ''
 m=txt(o,'Month');d=txt(o,'Day')
 if not m.isdigit():
  m=str('--- Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split().index(m[:3])) if m[:3] in 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split() else ''
 return y+('-'+m.zfill(2)+('-'+d.zfill(2) if d.isdigit() else '') if m else '')
def pub(o):
 c=o.find('MedlineCitation');a=c.find('Article');p=o.find('PubmedData')
 mesh=[i.text for i in c.findall('MeshHeadingList/MeshHeading/DescriptorName') if i.text]
 typ=[i.text for i in a.findall('PublicationTypeList/PublicationType') if i.text]
 title=txt(a,'ArticleTitle')
 ab=txt(a,'Abstract')
 online=date(a.find("ArticleDate[@DateType='Electronic']")) or date(p.find("History/PubMedPubDate[@PubStatus='epublish']"))
 printd=date(a.find('Journal/JournalIssue/PubDate'))
 author=a.find('AuthorList/Author')
 ids=sorted(set(re.findall(r'NCT\d{8}',ab+' '+txt(a,'DataBankList'),re.I)))
 return dict(id=txt(c,'PMID'),t=title,j=txt(a,'Journal/ISOAbbreviation') or txt(a,'Journal/Title'),d=online or printd,ed=bool(online),doi=txt(p,"ArticleIdList/ArticleId[@IdType='doi']"),by=(txt(author,'LastName')+' '+txt(author,'Initials')).strip() if author is not None else '',mesh=mesh,typ=typ,nct=[i.upper() for i in ids])
def search(lo,hi):
 term=Q+f' AND ({lo}: {hi}[crdt])'
 q=req(BASE+'esearch.fcgi',term=term,retmode='json',retmax=9999)['esearchresult']
 if int(q['count'])>9999:
  if lo>=hi:raise ValueError('query overflow')
  m=(lo+hi)//2
  return search(lo,m)|search(m+1,hi)
 if int(q['count'])!=len(q['idlist']):raise ValueError('search incomplete')
 return set(q['idlist'])
def papers(full=False):
 # Reconcile full PMID membership each run, update recent and amended records.
 wanted=search(1800,2019)|search(2020,2039)|set(focus)
 existing={i for i, in DB.execute('select id from rec')}
 if len(wanted)<max(2000,len(existing)*.88):raise ValueError('Unexpected shrinkage')
 recent=set()
 if meta('pub'):
  days=max(9,(dt.date.today()-dt.date.fromisoformat(meta('pub')[:10])).days+3)
  r=req(BASE+'esearch.fcgi',term=Q,datetype='mdat',reldate=days,retmax=9999,retmode='json')['esearchresult']
  recent=set(r['idlist'])&wanted
 todo=sorted(wanted if full else (wanted-existing)|recent,key=int,reverse=True)
 log('PubMed total',len(wanted),'to fetch',len(todo))
 for i in range(0,len(todo),170):
  chunk=todo[i:i+170]
  tree=req(BASE+'efetch.fcgi',id=','.join(chunk),retmode='xml')
  records=[pub(o) for o in tree.findall('PubmedArticle')]
  books={txt(o,'BookDocument/PMID') for o in tree.findall('PubmedBookArticle')}
  if set(chunk)-books-{p['id'] for p in records}:raise RuntimeError('Missing article batch')
  with DB:DB.executemany('insert or replace into rec values(?,?)',[(p['id'],dump(p)) for p in records])
  if i%850==0:log('Processed',i+len(chunk))
 with DB:
  DB.executemany('delete from rec where id=?',[(j,) for j in existing-wanted])
  setmeta('pub',dt.datetime.now().isoformat(timespec='seconds'))
def trials():
 q={'query.intr':' OR '.join('"'+s+'"' for s in terms+['FMT']),'fields':'NCTId,BriefTitle,Condition,InterventionName,OverallStatus,Phase,EnrollmentCount,LocationCountry,LeadSponsorName,HasResults,LastUpdatePostDate,StartDate,ReferencePMID,ReferenceType,StudyType,DesignAllocation','countTotal':'true','pageSize':300}
 version=req(TRIAL+'version')
 items={}; skipped=set()
 while True:
  raw=req(TRIAL+'studies',**q)
  if 'pageToken' not in q: expected=raw['totalCount']
  for study in raw['studies']:
   s=study['protocolSection']; ident=s['identificationModule'];st=s['statusModule'];ds=s.get('designModule',{})
   id=ident['nctId']
   hint=ident['briefTitle']+' '+' '.join(it['name'] for it in s.get('armsInterventionsModule',{}).get('interventions',[]))
   if not re.search('microbiot|microbiom|stool|f[ae]ecal|fecal|bacteriotherapy|intestinal flora|gut flora|faeces|feces',hint,re.I):
    skipped.add(id);continue
   items[id]=dict(id=id,t=ident['briefTitle'],s=st['overallStatus'],d=st['lastUpdatePostDateStruct']['date'],start=st.get('startDateStruct',{}).get('date',''),org=s['sponsorCollaboratorsModule']['leadSponsor']['name'],conds=s.get('conditionsModule',{}).get('conditions',[]),phase=ds.get('phases',[]),size=ds.get('enrollmentInfo',{}).get('count'),country=sorted({l['country'] for l in s.get('contactsLocationsModule',{}).get('locations',[]) if l.get('country')}),res=study.get('hasResults',False),links=[x.get('pmid') for x in s.get('referencesModule',{}).get('references',[]) if x.get('pmid') and x.get('type')=='RESULT'],random=ds.get('designInfo',{}).get('allocation')=='RANDOMIZED',kind=ds.get('studyType',''))
  if not raw.get('nextPageToken'):break
  q['pageToken']=raw['nextPageToken']
 if len(items)<100 or len(set(items)|skipped)!=expected:raise ValueError('Incomplete trial set')
 with DB:
  setmeta('studies',dump(list(items.values())));setmeta('stamp',version.get('dataTimestamp',''));setmeta('ct',dt.datetime.now().isoformat(timespec='seconds'))
 write('cache/screened_out.txt','\n'.join(sorted(skipped)));log('Trials',len(items),'ambiguous',len(skipped))

# Nonexclusive topics, deliberately conservative. English title / MeSH / trial conditions.
VOCAB=r"""消化|溃疡性结肠炎|ulcerative (?:procto)?colitis|colitis, ulcerative|\bUC\b
消化|克罗恩病|crohn
消化|肠易激综合征|irritable bowel|\bIBS\b
消化|炎症性肠病|inflammatory bowel disease|\bIBD\b
消化|便秘|constipation
消化|实验性结肠炎|experimental colitis|murine colitis|(?:induced|mouse|mice|relapsing) colitis|colitis in mice
感染|艰难梭菌感染|(?:clostridioides|clostridium|c\.) difficile|\br?CDI\b|\bc\. diff\b
感染|多重耐药菌相关|multidrug.resistant|multi.drug resistant|\bMDROs?\b
感染|脓毒症|\bsepsis\b
感染|新冠感染|covid.19|SARS.CoV.2
神经|帕金森病|parkinson
神经|阿尔茨海默病|alzheimer
神经|多发性硬化|multiple sclerosis
神经|脑卒中|\bstroke\b
神经|自闭症谱系障碍|autism|autistic
精神|抑郁症|depressive disorder|\bdepression\b
精神|焦虑障碍|anxiety disorders?
精神|精神分裂症|schizophren
代谢|肥胖|obesity|\bobese\b
代谢|糖尿病|diabetes|diabetic|\bT[12]DM\b
代谢|代谢综合征|metabolic syndrome
肝肾|脂肪性肝病|fatty liver|steatohepatitis|\b(?:NAFLD|MAFLD|MASLD|MASH|NASH)\b
肝肾|肝硬化|cirrhosis|cirrhotic
肝肾|肝性脑病|hepatic encephalopathy
肝肾|慢性肾病|chronic kidney|chronic renal|\bCKD\b
肿瘤|结直肠癌|(?:colon|colorectal|rectal) (?:cancer|neoplasm|carcinoma|tumor)|colorectal carcinoma
肿瘤|黑色素瘤|melanoma
肿瘤|肺癌|lung (?:neoplasm|cancer|carcinoma)|\bNSCLC\b
肿瘤|肾癌|renal cell carcinoma|kidney neoplasm
肿瘤|乳腺癌|breast (?:neoplasm|cancer|carcinoma)
肿瘤|白血病|leukemia|leukaemia
免疫|移植物抗宿主病|graft.versus.host|\b[a-z]?gvhd\b
免疫|类风湿关节炎|rheumatoid arthritis|arthritis, rheumatoid
免疫|系统性红斑狼疮|lupus erythematosus
免疫|银屑病|psoriasis
免疫|特应性皮炎|atopic dermatitis|dermatitis, atopic
免疫|哮喘|\basthma\b"""
labels=[r.split('|',2) for r in VOCAB.splitlines()]
rules=[re.compile(r,re.I) for g,n,r in labels]
def tag(s):return [i for i,r in enumerate(rules) if r.search(s)]
def article(a):
 t=a['t']; m='; '.join(a.pop('mesh'));p='; '.join(a.pop('typ'))
 a['g']=tag(t+'; '+m)
 if 'Retracted Publication' in p or 'Retraction of Publication' in p:k='撤稿相关'
 elif 'Published Erratum' in p:k='勘误'
 elif 'Meta-Analysis' in p or 'Systematic Review' in p or re.search('systematic review|meta.analysis',t,re.I):k='系统综述 / Meta'
 elif 'Review' in p or re.search(r'\breview\b',t,re.I):k='综述'
 elif 'Protocol' in p or re.search(r'\bprotocol\b',t,re.I):k='研究方案'
 elif 'Randomized Controlled Trial' in p:k='随机对照试验'
 elif 'Clinical Trial' in p:k='其他临床试验'
 elif 'Case Reports' in p:k='病例报告'
 elif re.search(r'\b(mice|murine|rats?|mouse|piglets?|zebrafish)\b',t+'; '+m,re.I):k='动物相关'
 elif 'Observational Study' in p:k='观察性研究'
 else:k='其他题录'
 a['k']=k
 return a
def build():
 from collections import Counter
 pubs=[article(json.loads(x)) for x, in DB.execute('select body from rec order by id desc')]
 trials=json.loads(meta('studies') or '[]')
 if not pubs or not trials:raise ValueError('Missing source snapshot')
 for t in trials:t['g']=tag(t['t']+'; '+'; '.join(t['conds']))
 for arr in [pubs,trials]:arr.sort(key=lambda item:item['d'],reverse=True)
 now=dt.date.today().isoformat()
 cnt=Counter(x['d'][:4] for x in pubs if x['d'] and x['d']<=now)
 write('cache/trend.csv','Year,Records\n'+''.join(k+','+str(cnt[k])+'\n' for k in sorted(cnt) if k>='2010'))
 data=dict(pubs=pubs,trials=trials,tags=[r[:2] for r in labels],date=meta('pub'),ct=meta('ct'),stamp=meta('stamp'),query=Q,terms=terms,day=now)
 write('data/atlas.js','window.ATLAS='+dump(data)+';\n')
 log('Published',len(pubs),len(trials))

if __name__=='__main__':
 html=Path('index.html').read_text(encoding='utf8')
 head,mark,tail=html.partition('window.ATLAS=')
 if not mark or not tail.startswith('{'):raise ValueError('Missing data section')
 previous,end=json.JSONDecoder().raw_decode(tail)
 trials()
 papers()
 build()
 payload=Path('data/atlas.js').read_text(encoding='utf8').removeprefix('window.ATLAS=').strip().removesuffix(';')
 data=json.loads(payload)
 for k,idfield in [('pubs','id'),('trials','id')]:
  ids={r[idfield] for r in data[k]}
  if len(ids)!=len(data[k]) or len(ids)<len(previous[k])*.9:raise ValueError('Check '+k+' before publishing')
  if k=='pubs' and not set(focus).issubset(ids):raise ValueError('Check featured records')
 write('index.html',head+mark+payload.replace('<',r'\u003c')+tail[end:])
 log('Snapshot updated')

