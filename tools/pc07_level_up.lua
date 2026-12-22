-- Project Epoch. Watch who levels up after a battle, or open Schala's status page.
-- Controller input, observation and private files only. It never writes game memory.
local root=assert(os.getenv('EPOCH_OUT'))
local route=os.getenv('EPOCH_ROUTE') -- pc07_dream_cast.lua plays the battle and stops the emulator
local keys=os.getenv('EPOCH_KEYS')   -- or a list such as "2740:x 2800!menu": press, or take a picture
local W,S,M=emu.memType.snesWorkRam,emu.memType.snesSaveRam,emu.memType.snesMemory
local poll,shots,done=0,{},false
local function hex(a,n)
 local out={}
 for i=0,n-1 do out[#out+1]=string.format('%02x',emu.read(a+i,W)) end
 return table.concat(out)
end
local function raw(a,n,t)
 local out={}
 for i=0,n-1 do out[#out+1]=string.char(emu.read(a+i,t or W)) end
 return table.concat(out)
end
local function val(a,n)
 local v=0
 for i=(n or 2)-1,0,-1 do v=v*256+emu.read(a+i,W) end
 return v
end
local function write(name,data)
 local f=assert(io.open(root..'/'..name,'wb'))
 assert(f:write(data))
 f:close()
end
local trace=assert(io.open(root..'/levels.tsv','wb'))
trace:write('poll\tevent\tseat\tcrossed\txp\trecord\tdetail\n')
local function mark(event,seat,crossed,xp,record,detail)
 trace:write(table.concat({poll,event,seat or '',crossed or '',xp or '',record or '',detail or ''},'\t'),'\n')
 trace:flush()
end
local function stop(err)
 if done then return end
 done=true
 if err then write('failure.txt',tostring(err)) end
 if not route then write('observed.srm',raw(0,8192,S)) end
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
local function record() return hex(val(0xb285),80) end

-- One pass per level for each battler, then for each reserve. $B28B is zero when the level rose.
for pc,event in pairs({[0xc1f626]='step',[0xc1f7b8]='grown'}) do
 exec(pc,function() mark(event,val(0xb1f4),emu.read(0xb28b,W)==0 and 1 or 0,val(0xb28c),record()) end)
end
exec(0xc1ec7f,function() -- a spell's damage: her level and Magic, then every enemy's Magic Defense
 local out={emu.read(0x5f3f,W),emu.read(0x5f66,W)}
 for i=3,10 do out[#out+1]=emu.read(0x5e69+128*i,W) end
 mark('damage',2,nil,nil,nil,table.concat(out,'/'))
end)
-- Battle messages come from the table at $CE:EF11. Number 4 is a level-up, 5 a learned Tech.
local message
exec(0xc257df,function()
 message=nil
 if hex(0x20d,3)~='11efce' then return end
 message=emu.read(0x20c,W)
 mark('message',val(0xb1f4),nil,nil,nil,string.format('%d:%s',message,hex(0x200,3)))
 if message==4 or message==5 then shots[poll+15]=string.format('banner_%d_%d',val(0xb1f4),message) end
end)
exec(0xc25a46,function() -- the name chosen for a message: address and length
 if message then mark('name',val(0xb1f4),nil,nil,nil,hex(0x237,4)) end
end)

if not route then write('power.bin',raw(0x1ff00,256)) end -- untouched power-on RAM

local plan={}
for at,mode,what in (keys or ''):gmatch('(%d+)([:!])(%S+)') do plan[tonumber(at)]={mode,what} end
local last=0
for at in pairs(plan) do last=math.max(last,at) end
emu.addEventCallback(guard(function()
 poll=poll+1
 if shots[poll] then write(shots[poll]..'.png',emu.takeScreenshot()) end
 if route then return end
 if poll==1 then write('boot.srm',raw(0,8192,S)) end
 local key={a=false,b=false,x=false,y=false,l=false,r=false,up=false,down=false,left=false,right=false,start=false,select=false}
 if poll<2700 then -- the load screen, as in pc07_dream_cast.lua
  key.left=poll==1800 or poll==1801
  key.a=poll>=2450 and poll<=2453
 end
 for back=0,2 do
  local step=plan[poll-back]
  if step and step[1]==':' then assert(key[step[2]]~=nil,step[2]);key[step[2]]=true end
 end
 local step=plan[poll]
 if step and step[1]=='!' then
  write(step[2]..'.png',emu.takeScreenshot())
  write(step[2]..'.bin',raw(0x2600,640)..raw(0x9a90,160)) -- live records, then the menu's copy of hers
  mark('page',nil,nil,nil,hex(0x2830,80),step[2])
 end
 emu.setInput(key,0)
 if poll==last+4 then stop() end
end),emu.eventType.inputPolled)

if route then
 local f=assert(io.open(route,'rb'))
 local source=f:read('a')
 f:close()
 assert(load(source,'@pc07_dream_cast.lua'))()
end
