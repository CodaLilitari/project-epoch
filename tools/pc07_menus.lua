-- Project Epoch. Press menu buttons at fixed polls and record what each page shows.
-- Controller input, observation and private files only. It never writes game memory.
local root=assert(os.getenv('EPOCH_OUT'))
local keys=assert(os.getenv('EPOCH_KEYS')) -- "2741-2743:x 2786!menu": hold a button, or record under a name
local T=emu.memType
local function raw(a,n,t)
 local out={}
 for i=0,n-1 do out[#out+1]=string.char(emu.read(a+i,t or T.snesWorkRam)) end
 return table.concat(out)
end
local function write(name,data)
 local f=assert(io.open(root..'/'..name,'wb'))
 assert(f:write(data))
 f:close()
end
local function guard(f)
 return function()
  local ok,msg=pcall(f)
  if not ok then write('failure.txt',tostring(msg));emu.stop(91) end
 end
end
local function wait(s) -- Mesen leaves out frames when it runs fast, but not after a pause
 local t=os.clock()+s
 while os.clock()<t do end
end
local function cells() -- one number for each 8 by 8 block of the picture
 local pixels,sum=emu.getScreenBuffer(),{}
 assert(#pixels==256*239,'picture size') -- seven empty lines come first
 for i=0,32*28-1 do sum[i]=0 end
 for i=0,256*224-1 do
  local at=(i//2048)*32+(i%256)//8
  sum[at]=(sum[at]*1000003+(pixels[7*256+1+i]&0xffffff))&0xffffffff
 end
 for i=0,32*28-1 do sum[i]=string.pack('<I4',sum[i]) end
 return table.concat(sum,'',0,32*28-1)
end
local hold,record,last,poll,passes={},{},0,0,0
for from,to,key in keys:gmatch('(%d+)%-(%d+):(%w+)') do hold[#hold+1]={tonumber(from),tonumber(to),key} end
for at,name in keys:gmatch('(%d+)!(%w+)') do record[tonumber(at)]=name;last=math.max(last,tonumber(at)) end
assert(last>0,'nothing to record')
write('power.bin',raw(0x1ff00,256)) -- untouched power-on RAM
-- every task of the menu has had its turn, and the menu waits for the next frame
emu.addMemoryCallback(guard(function() passes=passes+1 end),emu.callbackType.exec,0xc281b9,0xc281b9,emu.cpuType.snes,T.snesMemory)
local trace=assert(io.open(root..'/passes.tsv','wb'))
trace:write('name\tpoll\tpasses\n')
emu.addEventCallback(guard(function()
 poll=poll+1
 if poll==1 then write('boot.srm',raw(0,8192,T.snesSaveRam)) end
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
  wait(0.02)
  write(name..'.png',emu.takeScreenshot())
  write(name..'.bin',raw(0x1800,0x240)..raw(0x2400,0x900)..raw(0x2e00,0x1000) -- slots; bag, records and party; page text
   ..raw(0x100,256,T.snesCgRam)..raw(0,544,T.snesSpriteRam)..raw(0x9000,0x1400,T.snesVideoRam)..cells()) -- sprites
  trace:write(name,'\t',poll,'\t',passes,'\n');trace:flush()
 end
 emu.setInput(key,0)
 if record[poll+1] then wait(0.05) end
 if poll==last+4 then write('observed.srm',raw(0,8192,T.snesSaveRam));trace:close();emu.stop(64) end
end),emu.eventType.inputPolled)
