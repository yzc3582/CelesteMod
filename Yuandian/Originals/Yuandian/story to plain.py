import csv
with(
    open("story.csv","r") as inf,
    open("story.zh.txt","w") as zh,
    open("story.en.txt","w") as en
):
    x=csv.DictReader(inf)
    order=1
    for i in x:
        if int(i["play_order"])!=order:
            print(file=zh)
            print(file=en)
            order=int(i["play_order"])
        print(i["text"],file=zh if i["line"] in "12" else en)