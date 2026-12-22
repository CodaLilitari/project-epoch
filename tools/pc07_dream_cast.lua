-- Project Epoch p2. Cast learned Dream Techs after a fresh load.
-- Controller input, observation and private files only. It never writes game memory.
local root=assert(os.getenv('EPOCH_OUT'))
local after=os.getenv('EPOCH_AFTER') or ''
local W,S,M=emu.memType.snesWorkRam,emu.memType.snesSaveRam,emu.memType.snesMemory
local ME=2 -- Schala's battle seat
local plan={} -- "84:right,87" casts Silk Veil one step right of the default target, then Dreamfall
for id,steer in assert(os.getenv('EPOCH_CASTS')):gmatch('(%x%x):?([a-z]*)') do
 plan[#plan+1]={tonumber(id,16),steer~='' and steer or nil}
end
assert(#plan>0,'no casts requested')
local poll,done,n,phase,last=0,false,1,'walk',0
local active,animated,finished,rows,aimed,won,post,home
local point,slot,confirm,returned
local function get(a) return emu.read(a,W) end
local function val(a,n)
 local v=0
 for i=(n or 2)-1,0,-1 do v=v*256+get(a+i) end
 return v
end
local function bytes(a,n,t)
 local raw={}
 for i=0,n-1 do raw[i+1]=string.char(emu.read(a+i,t or W)) end
 return table.concat(raw)
end
local function hex(a,n,t)
 return (bytes(a,n,t):gsub('.',function(x) return string.format('%02x',x:byte()) end))
end
local function each(from,to,f)
 local out={}
 for i=from,to do out[#out+1]=tostring(f(i)) end
 return table.concat(out,'/')
end
local function write(name,raw)
 local f=assert(io.open(root..'/'..name,'wb'))
 assert(f:write(raw))
 f:close()
end
local function seats(offset,read)
 return function() return each(0,2,function(i) return read(offset+128*i) end) end
end
local columns={
 {'poll',function() return poll end},{'event'},{'cast',function() return n end},
 {'map',function() return hex(0x100,2) end},{'party',function() return hex(0x2980,3) end},
 {'battle',function() return hex(0xaeff,3) end},{'vehicle',function() return hex(0x2c4d,6) end},
 {'hp',seats(0x5e30,val)},{'mp',seats(0x5e34,val)},
 {'foes',function() return each(3,10,function(i) return val(0x5e30+128*i) end) end},
 {'row',function() return hex(0x9ee3,7) end},{'queue',function() return hex(0x93ee+7*ME,7) end},
 {'action',function() return hex(0xb18b,2) end},{'casters',function() return hex(0xb2ea,3) end},
 {'targets',function() return hex(0xad8d,12) end},{'anim',function() return hex(0xae91,3) end},
 {'package',function() return hex(0x9877,1) end},
 {'pending',function() return each(0,10,function(i) return val(0xb328+4*i) end) end},
 {'temp',seats(0x5e4e,get)},{'worn',seats(0x5e53,get)},{'timer',function() return hex(0xaf5e,3) end},
 {'liveTP',function() return val(0x2846,3) end},{'left',function() return val(0x285d) end},
 {'award',function() return val(0xb2db,3) end},{'learned',function() return hex(0xb3ce,24) end},
 {'clock',function() return hex(0x400,1) end},{'note'},
}
local trace=assert(io.open(root..'/events.tsv','wb'))
do
 local names={}
 for i,c in ipairs(columns) do names[i]=c[1] end
 trace:write(table.concat(names,'\t'),'\n')
end
local function mark(event,note)
 local row={}
 for i,c in ipairs(columns) do row[i]=tostring(c[2] and c[2]() or c[1]=='event' and event or note or '') end
 trace:write(table.concat(row,'\t'),'\n')
 trace:flush()
end
local function snapshot(name)
 write(name..'.bin',bytes(0x2600,640)..bytes(0x2ca0,80)..bytes(0x2980,9)..bytes(0x2c4d,6))
end
local function shot(name) write(name..'.png',emu.takeScreenshot()) end
local function castShot(name) shot(string.format('%d_%02x_%s',n,plan[n][1],name)) end
local function stop(err)
 if done then return end
 done=true
 write('observed.srm',bytes(0,8192,S))
 if err then
  pcall(mark,'failed',(tostring(err):gsub('[\t\n]',' ')))
  pcall(shot,'failure')
  write('failure.txt',tostring(err))
 end
 trace:close()
 emu.stop(err and 91 or 64)
end
local function safe(f)
 return function(...)
  if done then return end
  local ok,msg=pcall(f,...)
  if not ok then stop(msg) end
 end
end
local function exec(pc,f)
 emu.addMemoryCallback(safe(f),emu.callbackType.exec,pc,pc,emu.cpuType.snes,M)
end

write('power.bin',bytes(0x1ff00,256)) -- untouched power-on RAM
exec(0x4760fe,function() if poll>=2400 then snapshot('published');mark('published') end end)
-- One queued Tech, from its dispatch to the release of the queue.
exec(0xc1bb7a,function()
 if phase~='wait' or get(0xb18b)~=ME then return end
 assert(not active,'second dispatch in one cast')
 active,animated,finished=true,nil,nil
 mark('queued')
end)
for pc,event in pairs({[0xc1d573]='resolved',[0xc1d704]='aimed',[0xc1d70d]='staged',[0xc1bc1e]='paid',
 [0xc1ec7f]='apply',[0xc1bc21]='landed',[0xc1bdf5]='final',[0xc1bce1]='cancelled',
 [0xc1be71]='combo',[0xc1beee]='combo'}) do
 exec(pc,function() if active then mark(event) end end)
end
exec(0xc14612,function() if active and not animated then animated=poll;mark('animate') end end)
exec(0xc140e7,function()
 if active and animated and not finished and get(0x9876)~=0 and get(0x5d9b)==0 then finished=true;mark('complete') end
end)
exec(0xc14d0d,function() -- body pose requested by the caster's own script
 if active and get(0xa010)==0 and get(0xa014)==ME then mark('pose',string.format('%02x',get(0x80))) end
end)
exec(0xc1bcf8,function()
 if not active then return end
 mark('returned')
 active,rows,aimed,n,last=false,nil,nil,n+1,poll
 phase=plan[n] and 'command' or after=='expire' and 'expire' or 'finish'
end)
exec(0xc183bb,function() if phase~='walk' and not won then won=poll;mark('won') end end)
exec(0xc183f5,function() if won and not post then mark('reward') end end)
exec(0xfdadec,function() if won then mark('learned') end end)
exec(0xc183ff,function()
 if won and not post then post,phase=poll,'home';snapshot('post');mark('post') end
end)
-- The game's own save panel, as in pc07_mastery.
exec(0xc2d506,function() if point and not slot then slot=poll end end)
exec(0xc2cf61,function() if slot and not confirm then confirm=poll end end)
exec(0xc2cf51,function() if slot then snapshot('save');mark('save') end end)
exec(0x475124,function() if slot then mark('commit') end end)
exec(0xc2cf55,function() if slot then returned=poll;mark('saved') end end)

local function between(a,b,from) local t=poll-(from or 0);return t>=a and t<=b end
-- The walk from Gaspar to the Truce Canyon encounter matches pc07_mastery's repeat win.
local function walk(key)
 key.right=between(2700,2724)
 key.left=between(2764,2921) or between(4500,4610) or between(4670,4685) or between(4758,4877)
 key.up=between(2725,2820) or between(2926,2970) or between(4686,4757)
 key.b=key.left or key.right or key.up
 key.a=between(3030,3032) or between(3140,3142)
 if val(0x100)==0x70 and get(0x5e2d)==0 and get(0x5ead)==1 and get(0x5f2d)==7 and get(0x96f7)==1 then
  phase,last='command',poll
  mark('battle',hex(0x1b98,56))
 end
end
local function press(key,k) key[k]=true;last=poll end
local function ready() return get(0xa6d9+ME)==ME and get(0xa0d1+ME)==0 end
local function choose(key)
 if poll-last<20 or not ready() then return end
 local aiming=get(0x9609)~=0
 if phase=='command' then
  if aiming or get(0x95db)~=0 or get(0xa862)~=0 then return end
  if get(0xa6dd)~=ME or get(0x95d5)~=ME then press(key,'left')
  elseif get(0x95de)==0 then press(key,'down')
  else assert(get(0x95de)==1,'Tech command');press(key,'a');phase,rows='list',0 end
 elseif phase=='list' then
  if get(0x9ee3)==plan[n][1] then mark('row');castShot('menu');press(key,'a');phase='aim'
  else assert(rows<8,'spell not listed');rows=rows+1;press(key,'down') end
 elseif phase=='aim' and aiming and get(0x9613)&128==0 then
  if plan[n][2] and not aimed then aimed=true;press(key,plan[n][2]);return end
  mark('confirm');castShot('target')
  press(key,'a');phase='wait'
 elseif phase=='aim' and not aiming and poll-last>=60 then
  mark('declined');castShot('declined')
  press(key,'b');phase='back'
 elseif phase=='back' then
  assert(not aiming,'left the spell list')
  rows,aimed,n,last=nil,nil,n+1,poll
  phase=plan[n] and 'command' or 'finish'
 end
end
local function finish(key) -- plain Attack commands until the battle ends
 key.a=poll>last+20 and (poll-last)%18<3
end
local function goHome(key)
 local t=poll-post
 if after~='save' then
  if t==130 or t==220 then mark('step',each(0,1,function(i) return val(i==0 and 0x1802 or 0x1836)//16 end)) end
  key.right=t>130 and t<=220
  if t==130 then shot('home') end
  if t==240 then snapshot('home');mark('home');stop() end
  return
 end
 -- pc07_mastery's return to Gaspar, shifted to begin 160 polls after this victory.
 local from=post+160-8121
 local function at(a,b) return between(a,b,from) end
 key.right=at(8121,8200) or at(8294,8335) or at(8420,8475) or at(8484,8492) or at(10145,10305)
 key.down=at(8201,8293) or at(10100,10144) or at(10244,10292) or at(10306,10340)
 key.left=at(10341,10374)
 key.up=at(8476,8483)
 key.b=(key.right or key.down or key.left) and not at(8484,8492)
 key.a=at(8493,8630) and (poll-from-8493)%20<3
 if not point and val(0x100)==0x1d0 and get(0x117)==0 and get(0x11f)==1 and get(0x101cf)&128~=0 then
  point=poll;mark('point')
 end
 if not point then return end
 for k in pairs(key) do key[k]=false end
 key.right=poll<point+6
 key.a=not slot and between(50,53,point) or slot~=nil and between(2,3,slot) or confirm~=nil and between(10,11,confirm)
 key.x=not slot and between(160,163,point)
 if returned and poll>=returned+8 then snapshot('home');mark('home');shot('home');stop() end
end
emu.addEventCallback(safe(function()
 poll=poll+1
 assert(poll<14000,'controller route timed out')
 local key={a=false,b=false,x=false,y=false,l=false,r=false,up=false,down=false,left=false,right=false,start=false,select=false}
 if poll==1 then write('boot.srm',bytes(0,8192,S)) end
 if poll==2700 then snapshot('ready');mark('ready') end
 if poll<2700 then
  key.left=poll==1800 or poll==1801
  key.a=poll>=2450 and poll<=2453
 elseif phase=='walk' then assert(poll<5750,'battle not reached');walk(key)
 elseif phase=='home' then goHome(key)
 elseif phase=='expire' then
  local kept=get(0x5e4e)|get(0x5ece)|get(0x5f4e)
  if kept==0 then mark('expired');phase,last='finish',poll end
  assert(poll-last<3000,'temporary status never ended')
 elseif phase=='finish' then finish(key)
 else choose(key) end
 if not done then emu.setInput(key,0) end
end),emu.eventType.inputPolled)
emu.addEventCallback(safe(function()
 if active and animated then
  local t=poll-animated
  if t%20==0 then castShot(string.format('%03d',t)) end
 end
end),emu.eventType.endFrame)
