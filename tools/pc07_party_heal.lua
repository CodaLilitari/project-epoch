-- Project Epoch. Restore the party at the End of Time, by the healing light or with a Shelter.
-- Controller input, observation and private files only. It never writes game memory.
local root=assert(os.getenv('EPOCH_OUT'))
local keys=assert(os.getenv('EPOCH_KEYS')) -- "2701-2760:up 2800!name": hold a button, or record under a name
local W,S,M=emu.memType.snesWorkRam,emu.memType.snesSaveRam,emu.memType.snesMemory
local poll,done,op=0,false,nil
local function raw(a,n,t)
 local out={}
 for i=0,n-1 do out[#out+1]=string.char(emu.read(a+i,t or W)) end
 return table.concat(out)
end
local function val(a) return emu.read(a,W)+256*emu.read(a+1,W) end
local function write(name,data)
 local f=assert(io.open(root..'/'..name,'wb'))
 assert(f:write(data))
 f:close()
end
local trace=assert(io.open(root..'/events.tsv','wb'))
trace:write('poll\tevent\tresult\tmap\thp\tmp\n')
local function mark(event,result)
 local hp,mp={},{}
 for i=0,7 do hp[#hp+1]=val(0x2603+80*i);mp[#mp+1]=val(0x2607+80*i) end
 trace:write(table.concat({poll,event,result or '',string.format('%04x',val(0x100)),table.concat(hp,'/'),table.concat(mp,'/')},'\t'),'\n')
 trace:flush()
end
local function stop(err)
 if done then return end
 done=true
 if err then write('failure.txt',tostring(err)) end
 write('observed.srm',raw(0,8192,S))
 trace:close()
 emu.stop(err and 91 or 64)
end
local function guard(f)
 return function(...)
  if done then return end
  local ok,msg=pcall(f,...)
  if not ok then stop(msg) end
 end
end
local function exec(pc,f) emu.addMemoryCallback(guard(f),emu.callbackType.exec,pc,pc,emu.cpuType.snes,M) end
-- Party operations 6 (HP) and 7 (MP), and the dispatcher's next instruction after either one.
exec(0xc28d05,function() op='hp';mark(op) end)
exec(0xc28d45,function() op='mp';mark(op) end)
exec(0xc28c4d,function() if op then mark(op..' done',emu.getState()['cpu.a']&255);op=nil end end)

local hold,record,last={},{},0
for from,to,key in keys:gmatch('(%d+)%-(%d+):(%w+)') do hold[#hold+1]={tonumber(from),tonumber(to),key} end
for at,name in keys:gmatch('(%d+)!(%w+)') do record[tonumber(at)]=name;last=math.max(last,tonumber(at)) end
assert(last>0,'nothing to record')
write('power.bin',raw(0x1ff00,256)) -- untouched power-on RAM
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
 local name=record[poll]
 if name then
  write(name..'.png',emu.takeScreenshot())
  write(name..'.bin',raw(0x2600,640)..raw(0x2ca0,80)..raw(0x2980,9)..raw(0x2c4d,6)..raw(0x2400,512))
  mark(name)
 end
 emu.setInput(key,0)
 if poll==last+4 then stop() end
end),emu.eventType.inputPolled)
