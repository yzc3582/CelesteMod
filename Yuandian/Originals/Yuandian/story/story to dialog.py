import csv
with(
    open("story.csv","r") as inf,
    open("Simplified Chinese.txt","w") as zh,
    open("English.txt","w") as en
):
    x=csv.DictReader(inf)
    order=0
    for i in x:
        if int(i["play_order"])!=order:
            order=int(i["play_order"])
            print(f"\nyzc3582_YuandianAxpokl_axpoklYdOsb_{order:02d}_A= ",file=zh,end="")
            print(f"\nyzc3582_YuandianAxpokl_axpoklYdOsb_{order:02d}_A= ",file=en,end="")
        print(
            f"{'{'}{i["color_hex"]}{'}'}{i["text"]}{{#}}",
            end="{n}" if i["line"] in "13" else "",
            file=zh if i["line"] in "12" else en
        )