-- Project Epoch p2. Controller input, observation and private files only.
local root = assert(os.getenv('EPOCH_OUT'))
local mode = assert(os.getenv('EPOCH_MODE'))
local count = assert(tonumber(os.getenv('EPOCH_COUNT')))
local W,S = emu.memType.snesWorkRam,emu.memType.snesSaveRam
local poll,done,stage = 0,false,0
local point,slot,confirm,returned,post
local function bytes(a,n,t)
 local raw={}
 for i=0,n-1 do raw[i+1]=string.char(emu.read(a+i,t or W)) end
 return table.concat(raw)
end
local function hex(a,n,t)
 return (bytes(a,n,t):gsub('.',function(x) return string.format('%02x',x:byte()) end))
end
local function val(a,n)
 local v=0
 for i=(n or 2)-1,0,-1 do v=v*256+emu.read(a+i,W) end
 return v
end
local function write(name,raw)
 local f=assert(io.open(root..'/'..name,'wb'))
 assert(f:write(raw))
 f:close()
end
local trace=assert(io.open(root..'/events.tsv','wb'))
trace:write('poll\tevent\tmap\tparty\tbattle\tvehicle\tliveTP\tleft\tflags\tworkTP\tworkLeft\tworkFlags\taward\tseat\tqueue\tcursor\talerts\tspell\tmeta\trows\tsize\tchosen\tmp\n')
local function mark(event)
 trace:write(table.concat({poll,event,hex(0x100,2),hex(0x2980,3),hex(0xaeff,3),hex(0x2c4d,6),
  val(0x2846,3),val(0x285d),val(0x2832,1),val(0x5f43,3),val(0x5f5a),val(0x5f2f,1),
  val(0xb2db,3),val(0xb2d0,1),hex(0xb3ce,24),val(0xb3cc),hex(0xb2b3,3),val(0x201,1),
  hex(0x1e66,2,S),hex(0xf00,9),val(0xf49,1),val(0xf4c,1),val(0x9890,1)},'\t'),'\n')
 trace:flush()
end
local function snapshot(name)
 write(name..'.bin',bytes(0x2600,640)..bytes(0x2ca0,80)..bytes(0x2980,9)..bytes(0x2c4d,6))
end
local function stop(err)
 if done then return end
 done=true
 write('observed.srm',bytes(0,8192,S))
 trace:close()
 if err then write('failure.txt',tostring(err)) end
 emu.stop(err and 91 or 64)
end
local function safe(f)
 return function(...)
  if done then return end
  local ok,msg=pcall(f,...)
  if not ok then stop(msg) end
 end
end
local points={
 [0x4760fe]='published',[0xc2e694]='continue',[0xc183bb]='won',
 [0x4b3100]='dispatch',[0xc1f39a]='vanilla',[0xc183f5]='reward',
 [0xfdadec]='message',[0xc25a2e]='caster',[0xc25aa8]='spell',
 [0xc183ff]='post',[0xc2d506]='slot',[0xc2cf61]='confirm',
 [0xc2cf51]='save',[0x475124]='commit',[0xc2cf55]='returned'
}
for pc,event in pairs(points) do
 emu.addMemoryCallback(safe(function()
  if poll<2400 then return end
  if event=='slot' or event=='confirm' then
   if event=='slot' and point and not slot then slot=poll end
   if event=='confirm' and slot and not confirm then confirm=poll end
   return
  end
  if event=='returned' then returned=poll end
  if event=='post' then post=poll end
  if event=='published' or event=='save' or event=='post' then snapshot(event) end
  mark(event)
 end),emu.callbackType.exec,pc,pc,emu.cpuType.snes,emu.memType.snesMemory)
end

local pad={}
for a,b,k,d in (os.getenv('EPOCH_PAD') or ''):gmatch('(%d+)%-(%d+):([a-z+]+)/?(%d*)') do
 pad[#pad+1]={tonumber(a),tonumber(b),k,tonumber(d) or 1}
end
local function menu(key)
 if poll<2740 or (poll-2740)%70~=0 then return end
 if poll==2740 then key.x=true
 elseif stage==0 then
  if val(0x67,1)==3 then stage=1; key.down=true
  elseif val(0x411,1)==2 then key.a=true else key.right=true end
 elseif stage==1 then stage=2; key.down=true
 elseif stage==2 then mark('menu');stage=3;key.a=true
 elseif stage<=count+2 then
  mark('select')
  if stage==count+2 then write('last.png',emu.takeScreenshot()) end
  stage=stage+1;key.down=true
 else mark('wrap');stop() end
end
local function replay(key)
 for _,v in ipairs(pad) do
  if poll>=v[1] and poll<=v[2] and (poll-v[1])%v[4]<3 then
   for k in v[3]:gmatch('%a+') do assert(key[k]~=nil,k);key[k]=true end
  end
 end
 if poll>=4536 and poll<=4570 and val(0x100)==0x1d0 and val(0x1882)//16==118 then
  local x=val(0x1802)//16
  if x>200 then key.left=true;key.b=true elseif x<196 then key.right=true;key.b=true end
 end
 if poll==7485 then write('notification.png',emu.takeScreenshot()) end
 if not post or poll<=8000 then return end
 if not point and val(0x100)==0x1d0 and val(0x117,1)==0 and val(0x11f,1)==1 and val(0x101cf,1)&128~=0 then
  point=poll;mark('point')
 end
 if not point then return end
 for k in pairs(key) do key[k]=false end
 if poll<point+6 then key.right=true end
 if not slot and poll>=point+50 and poll<point+54 then key.a=true end
 if not slot and poll>=point+160 and poll<point+164 then key.x=true end
 if slot and poll>=slot+2 and poll<slot+4 then key.a=true end
 if confirm and poll>=confirm+10 and poll<confirm+12 then key.a=true end
 if returned and poll>=returned+8 then mark('saved');stop() end
end
local function again(key)
 local function within(a,b) return poll>=a and poll<=b end
 key.right=within(2700,2724)
 key.left=within(2764,2921) or within(4500,4610) or within(4670,4685) or within(4758,4877)
 key.up=within(2725,2820) or within(2926,2970) or within(4686,4757)
 key.b=key.left or key.right or key.up
 key.a=within(3030,3032) or within(3140,3142) or (poll>=4900 and (poll-4900)%18<3)
 if post and poll>post+15 then mark('repeat');stop() end
end
emu.addEventCallback(safe(function()
 poll=poll+1
 assert(poll<11000 and (mode~='menu' or poll<4600),'controller route timed out')
 local key={a=false,b=false,x=false,y=false,l=false,r=false,up=false,down=false,left=false,right=false,start=false,select=false}
 if poll==1 then write('boot.srm',bytes(0,8192,S)) end
 if poll==2700 then mark('ready');snapshot('ready') end
 if poll<2700 then
  key.left=poll==1800 or poll==1801
  key.a=poll>=2450 and poll<=2453
 elseif mode=='menu' then menu(key)
 elseif mode=='again' then again(key)
 else replay(key) end
 if not done then emu.setInput(key,0) end
end),emu.eventType.inputPolled)
