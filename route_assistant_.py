import tkinter as t
from tkinter import ttk,messagebox,filedialog
import json,math,time,threading,subprocess,os,sys
class App:
 def __init__(self):
  self.r=t.Tk();self.r.title('悦跑圈路线模拟测试助手');self.r.geometry('960x760');self.points=[];self.stop=threading.Event()
  self.vars={}
  for label,value in [('MuMu CLI路径',r'D:\豆姐的任务文件夹\MuMu Player 12\nx_main\mumu-cli.exe'),('模拟器编号','0'),('中心经度 BD09','113.537321'),('中心纬度 BD09','34.815870'),('每像素米数','0.515555556'),('距离（公里）','3'),('配速（分:秒/公里）','5:00'),('开始延迟（秒）','10')]:
   row=ttk.Frame(self.r);row.pack(fill='x');ttk.Label(row,text=label,width=26).pack(side='left');v=t.StringVar(value=value);self.vars[label]=v;ttk.Entry(row,textvariable=v).pack(side='left',fill='x',expand=True)
  ttk.Label(self.r,text='左键添加路线点（自动闭合），右键撤销。画布中心对应上方经纬度；上北下南。').pack()
  self.c=t.Canvas(self.r,bg='#e7f2eb',height=350);self.c.pack(fill='both',expand=True);self.c.bind('<Button-1>',self.add);self.c.bind('<Button-3>',self.undo)
  row=ttk.Frame(self.r);row.pack(fill='x')
  for title,fn in [('默认操场',self.oval),('清空',self.clear),('计算',self.calc),('导出路线',self.save),('导入路线',self.load),('开始定位回放',self.start),('停止',self.stop.set)]:ttk.Button(row,text=title,command=fn).pack(side='left')
  self.status=t.StringVar(value='仅用于模拟测试；请在悦跑圈手动开始和结束记录。');ttk.Label(self.r,textvariable=self.status).pack();self.r.protocol('WM_DELETE_WINDOW',self.close);self.r.after(200,self.oval)
  if '--test-replay' in sys.argv:
   if '--test-offset' in sys.argv:
    self.vars['距离（公里）'].set('3.04');self.vars['开始延迟（秒）'].set('0')
   self.r.after(1000,self.start)
  self.r.mainloop()
 def value(self,k):return self.vars[k].get()
 def clear(self):self.points=[];self.draw()
 def add(self,e):self.points.append((e.x-self.c.winfo_width()/2,self.c.winfo_height()/2-e.y));self.draw()
 def undo(self,e):
  if self.points:self.points.pop();self.draw()
 def draw(self):
  self.c.delete('all');w,h=self.c.winfo_width()/2,self.c.winfo_height()/2;self.c.create_line(w-8,h,w+8,h,fill='gray');self.c.create_line(w,h-8,w,h+8,fill='gray')
  if len(self.points)>1:self.c.create_line(*[z for x,y in self.points+[self.points[0]] for z in (w+x,h-y)],fill='#e64255',width=3)
 def oval(self):
  self.points=[]
  for i in range(81):
   a=2*math.pi*i/80;self.points.append((73.8*math.cos(a),76.5*(1 if math.sin(a)>=0 else -1)+73.8*math.sin(a)))
  self.draw()
 def config(self):
  if len(self.points)<3:raise ValueError('请至少添加三个路线点')
  scale=float(self.value('每像素米数'));km=float(self.value('距离（公里）'));m,s=map(float,self.value('配速（分:秒/公里）').split(':'));pace=m*60+s
  if scale<=0 or km<=0 or pace<=0 or not 0<=s<60:raise ValueError('距离、比例、配速必须为有效正数')
  pts=[(x*scale,y*scale) for x,y in self.points];edges=[math.dist(pts[i],pts[(i+1)%len(pts)]) for i in range(len(pts))]
  if sum(edges)<1:raise ValueError('路线太短')
  return pts,edges,km*1000,1000/pace
 def calc(self):
  try:
   p,e,d,v=self.config();self.status.set(f'单圈 {sum(e):.1f} 米；约 {d/sum(e):.2f} 圈；计划用时 {d/v/60:.2f} 分钟')
  except Exception as e:messagebox.showerror('参数错误',str(e))
 def save(self):
  path=filedialog.asksaveasfilename(defaultextension='.json')
  if path:
   with open(path,'w',encoding='utf8') as f:json.dump({'points':self.points,'settings':{k:v.get() for k,v in self.vars.items()}},f,ensure_ascii=False)
 def load(self):
  path=filedialog.askopenfilename(filetypes=[('路线','*.json')])
  if not path:return
  try:
   with open(path,encoding='utf8') as f:o=json.load(f)
   pts=[(float(x),float(y)) for x,y in o['points']]
   self.points=pts
   for k,v in o['settings'].items():
    if k in self.vars:self.vars[k].set(v)
   self.draw()
  except Exception as e:messagebox.showerror('导入失败',str(e))
 def start(self):
  if hasattr(self,'worker') and self.worker.is_alive():return
  try:
   p,e,d,v=self.config();cli=self.value('MuMu CLI路径');idx=self.value('模拟器编号');lon=float(self.value('中心经度 BD09'));lat=float(self.value('中心纬度 BD09'));delay=float(self.value('开始延迟（秒）'))
   if not os.path.isfile(cli):raise ValueError('MuMu CLI路径不存在')
   if not -85<lat<85 or not -180<=lon<=180 or delay<0:raise ValueError('经纬度或延迟不正确')
  except Exception as ex:messagebox.showerror('无法开始',str(ex));return
  self.stop.clear()
  def worker():
   def update(msg):
    self.r.after(0,lambda:self.status.set(msg))
    if '--test-replay' in sys.argv:
     with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'replay-status.json'),'w',encoding='utf8') as f:json.dump({'time':time.time(),'status':msg},f,ensure_ascii=False)
   def locate(distance):
    s=distance%sum(e)
    for i,length in enumerate(e):
     if s<=length and length>0:
      q=p[(i+1)%len(p)];x=p[i][0]+(q[0]-p[i][0])*s/length;y=p[i][1]+(q[1]-p[i][1])*s/length;break
     s-=length
    r=subprocess.run([cli,'control','-v',idx,'tool','location','-lon',str(lon+x/(111320*math.cos(math.radians(lat)))),'-lat',str(lat+y/110940)],capture_output=True,text=True,timeout=10,creationflags=0x08000000)
    if r.returncode or json.loads(r.stdout).get('errcode')!=0:raise RuntimeError(r.stdout or r.stderr)
   try:
    offset=3000 if '--test-offset' in sys.argv else 0
    locate(offset)
    for n in range(math.ceil(delay)):
     update(f'请在悦跑圈开始跑步；{math.ceil(delay)-n} 秒后回放');
     if self.stop.wait(1):return
    begin=time.monotonic()
    while not self.stop.is_set():
     dist=min(d,offset+(time.monotonic()-begin)*v);locate(dist);update(f'模拟定位：{dist/1000:.3f} / {d/1000:.3f} 公里')
     if dist>=d:update('回放完成。请检查悦跑圈实际距离，手动结束并保存记录。');return
     self.stop.wait(1)
    update('已停止定位回放；请在悦跑圈检查并结束记录。')
   except Exception as ex:update('定位失败：'+str(ex))
  self.worker=threading.Thread(target=worker,daemon=True);self.worker.start()
 def close(self):self.stop.set();self.r.destroy()
if __name__=='__main__':App()

