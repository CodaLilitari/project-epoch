-- Project Epoch. Record every fighter's victory pose after a battle, or the menu sprites on the exchange screen.
-- Controller input, observation and private files only. It never writes game memory.
local root=assert(os.getenv('EPOCH_OUT'))
local route=os.getenv('EPOCH_ROUTE') -- pc07_dream_cast.lua plays the battle and stops the emulator
local keys=os.getenv('EPOCH_KEYS')   -- or "2740-2742:y 3160!end": hold a button, or record under a name
local W,S,M=emu.memType.snesWorkRam,emu.memType.snesSaveRam,emu.memType.snesMemory
local function get(a) return emu.read(a,W) end
local function raw(a,n,t)
 local out={}
 for i=0,n-1 do out[#out+1]=string.char(emu.read(a+i,t or W)) end
 return table.concat(out)
end
local function write(name,data)
 local f=assert(io.open(root..'/'..name,'wb'))
 assert(f:write(data))
 f:close()
end
local trace=assert(io.open(root..'/poses.tsv','wb'))
local function row(...) trace:write(table.concat({...},'\t'),'\n');trace:flush() end
local function guard(f)
 return function()
  local ok,msg=pcall(f)
  if not ok then write('failure.txt',tostring(msg));emu.stop(91) end
 end
end

if route then
 local frames,began,ended=0,nil,nil
 local function exec(pc,f) emu.addMemoryCallback(guard(f),emu.callbackType.exec,pc,pc,emu.cpuType.snes,M) end
 row('frame','event','seat','step','picture','facing')
 exec(0xc1356d,function() began=frames;row(0,'start','','','','') end)
 exec(0xc13702,function()
  if not began or ended then return end
  local seat=get(0x9679)
  row(frames-began,'pose',seat,get(0x5dc1+seat),get(0x967b),get(0x96db+seat))
 end)
 exec(0xc13699,function() if began and not ended then ended=frames;row(frames-began,'end','','','','') end end)
 emu.addEventCallback(guard(function()
  frames=frames+1
  local t=began and frames-began
  if t and t<=170 and t%2==0 then write(string.format('v_%03d.png',t),emu.takeScreenshot()) end
 end),emu.eventType.endFrame)
 local f=assert(io.open(route,'rb'))
 local source=f:read('a')
 f:close()
 assert(load(source,'@pc07_dream_cast.lua'))()
 return
end

local hold,record,last,poll,seen={},{},0,0,{}
for from,to,key in assert(keys):gmatch('(%d+)%-(%d+):(%w+)') do hold[#hold+1]={tonumber(from),tonumber(to),key} end
for at,name in keys:gmatch('(%d+)!(%w+)') do record[tonumber(at)]=name;last=math.max(last,tonumber(at)) end
assert(last>0,'nothing to record')
write('power.bin',raw(0x1ff00,256)) -- untouched power-on RAM
row('poll','slot','bank','animation','step','picture')
emu.addEventCallback(guard(function()
 poll=poll+1
 if poll==1 then write('boot.srm',raw(0,8192,S)) end
 local key={a=false,b=false,x=false,y=false,l=false,r=false,up=false,down=false,left=false,right=false,start=false,select=false}
 if poll<2700 then -- the load screen, as in pc07_dream_cast.lua
  key.left=poll==1800 or poll==1801
  key.a=poll>=2450 and poll<=2453
 end
 for _,h in ipairs(hold) do
  if poll>=h[1] and poll<=h[2] then assert(key[h[3]]~=nil,h[3]);key[h[3]]=true end
 end
 if poll>2700 then
  for slot=0,8 do -- menu sprites: $40 bytes each from $1800
   local at=0x1800+0x40*slot
   local now=table.concat({get(at+9),get(at+0x12),get(at+0x16),get(at+3)},'\t')
   if get(at)<128 and seen[slot]~=now then seen[slot]=now;row(poll,slot,now) end
  end
 end
 if record[poll] then
  write(record[poll]..'.png',emu.takeScreenshot())
  write(record[poll]..'.bin',raw(0x2600,640)..raw(0x2ca0,80)..raw(0x2980,9)..raw(0x2c4d,6))
 end
 emu.setInput(key,0)
 if poll==last+4 then write('observed.srm',raw(0,8192,S));trace:close();emu.stop(64) end
end),emu.eventType.inputPolled)
