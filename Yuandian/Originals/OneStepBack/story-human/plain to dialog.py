def p2d(infname:str,oufname:str):
    with(
        open(infname,"r") as inf,
        open(oufname,"w") as ouf
    ):
        lis=[]
        order=0
        for i in inf:
            i=i.strip()
            if not i:
                order+=1
                print(f"\nyzc3582_YuandianAxpokl_axpoklYdOsb_{order:02d}_B=",'{n}'.join(lis),file=ouf,end="")
                lis.clear()
            else:
                lis.append(i)
        if lis:
            order+=1
            print(f"\nyzc3582_YuandianAxpokl_axpoklYdOsb_{order:02d}_B=",'{n}'.join(lis),file=ouf,end="")
p2d("story.en.txt","English.txt")
p2d("story.zh.txt","Simplified Chinese.txt")