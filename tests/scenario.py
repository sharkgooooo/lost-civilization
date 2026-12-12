"""A synthetic fixture for reproducible play. Spoilers for the worked example only."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lost-civilization" / "scripts"))
import ledger as lc


def world():
    c = dict(land="苇湾，潮沟东浅西深，黏土多，木材靠上游，秋季可运盐",
             people="三村合计约300→480→420→120人，约300人转居内湾，季工另计",
             power="家船共议→两家轮值掌仓→新津分账，泊位权可继承",
             economy="渔盐换粟，盛期年净食物约330人年，外购160；浅滩后改短途转运",
             speech="湾语，库房雇用记签人，渔家多口传",
             belief="归潮祭，官记称首家开津，船歌称众家共筑",
             home="母家传船，少年跟舅父学辨潮，日食鱼粟，淡季修篷",
             ideas="靠潮尺传授水位，以容计税和以重计税两派争执",
             conflict="掌仓家试图垄断，遭抵制后分账。无全湾战争和整城大火",
             transition="东沟淤浅提高运价，分账后仓运迁移，旧村续居",
             contact="内湾供粟，沿岸交换盐，内湾采用小量器",
             writing=dict(grammar="表意左至右，主宾动，量后置，否定在动词前，音节CV",
                          lex=dict(A="la 甲", M="ma 粟", N="nu 盐", K="mi 大量器",
                                   P="tu 小量器", S="si 收", T="ta 送", R="su 潮名",
                                   L="li 津", V="ku 仓", D="na 否定", B="ki 家", I="i 一划"),
                          numbers="一划为一，十划另扎，K等于4P，i为独立元音特例",
                          variants="东湾第60年起 M 右加短点，内湾沿用旧体",
                          registers="账签可略主语，祭词重呼潮名，家信可省单位",
                          texts={}))
    for i, (tokens, line, context) in enumerate([
            ("A M I I K S", "A M II K S", "早期甲收粟二大量器"),
            ("A N I I K T", "A N II K T", "早期甲送盐二大量器"),
            ("A M I P S", "A M· I P S", "晚期东湾甲收粟一小量器")], 1):
        c["writing"]["texts"][f"X{i}"] = dict(
            tokens=tokens.split(), surface=line, visible=line if i != 3 else "□ M· I P □",
            context=context, event="F2" if i < 3 else "F3")
    events = {}
    for i, (a, z, what) in enumerate([
            (1, 24, "三村筑泊地，家船集盐"),
            (25, 59, "贸易扩大，轮值仓收发货签；西室修灶倒灰"),
            (60, 92, "东沟淤浅，运价上涨，两家分账，记号地方化"),
            (93, 150, "仓运转往内湾，西室改晒场，东岸沉积持续")], 1):
        events[f"F{i}"] = dict(civ="C1", start=a, end=z, what=what,
                               parents=[] if i == 1 else [f"F{i-1}"])
    sources = {}
    for i, (event, year, site, layer, path, methods, bounds, units) in enumerate([
            ("F2", 49, "西室", "L2", "修灶倒灰→被踩踏→雨蚀断面", ["photo","section","sample"],
             "灰带断续，夹踩踏面，炭屑混入，不能直接确定火灾", 2),
            ("F2", 39, "旧仓", "L3", "货签弃置→封填→旧藏摹本", ["facsimile"], "仅摹写", 0),
            ("F2", 40, "旧仓", "L3", "货签弃置→封填→旧藏摹本", ["facsimile"], "仅摹写", 0),
            ("F3", 77, "东湾", "L1", "入沟→水蚀→馆藏", ["facsimile"], "首尾缺", 0),
            ("F4", 102, "东岸", "L1", "潮滩淤积覆盖地表", ["walk"], "走查不见建筑", 0)
            ], 1):
        s = dict(event=event, site=site, layer=layer, formed=year,
                 path=path, methods=methods, bounds=bounds, units=units)
        if 2 <= i <= 4:
            s.update(writer="C1", text=f"X{i-1}")
        sources[f"S{i}"] = s
    return dict(id="W27", salt="fixed-test-only", civs={"C1":c}, events=events,
                sources=sources, gaps={"edge":["浅灰","灰白"]}, fantasy=False,
                limits={"time":"地方年，现代另计", "forbid":"无全城火灾", "tech":"光学、剖面、摹本"},
                queue={"东岸队":"D1至D6花3点走查，D9公布结果，预算8",
                       "馆方":"D1至D5整理，花2点，预算6，D5可查两张旧摹本"})


def start():
    return lc.new(world(), "苇湾西室，真实，L0，幻想关。两人获准记录断面，地表可见一条断续灰带。")


def link(src, method, use=0, key=None):
    return dict(src=src, method=method, use=use, key=key or src + "." + method)


def observe(b, claim="全城同日焚毁"):
    b = lc.step(b, "提出假说", 1, notes={"hypotheses":[dict(
        id="H1", v=1, claim=claim, pro=[], con=[], unknown="灰带来源与覆盖范围",
        alt="局部堆积", test="比较连续剖面", level="未检验")]})
    return lc.step(b, "比例摄影", 2, cost=1,
                   facts={"E1":"灰带向西延伸约1.2米，中间断开两处。"},
                   links={"E1":link("S1","photo")})


def finish(b):
    b = lc.step(b, "清理已准许的局部断面", 5, cost=3,
                facts={"E2":"上下两层薄灰之间有一层致密细土，表面留有浅凹。"},
                links={"E2":link("S1","section")},
                state={"馆方":"两份摹本开放，余4点"})
    texts = b["core"]["civs"]["C1"]["writing"]["texts"]
    b = lc.step(b, "比对两份摹本", 6,
                facts={"E3":texts["X1"]["visible"],"E4":texts["X2"]["visible"]},
                links={"E3":link("S2","facsimile"),"E4":link("S3","facsimile")},
                notes={"readings":["R1 v1，II 是税？未识别，无独立语义锚点"]},
                state={"东岸队":"走查完成，余5点，待公开"})
    b = lc.step(b, "仅观察到第9日", 9, facts={"E5":"东岸队在已走查地表未见建筑。"},
                links={"E5":link("S5","walk")}, notes={"published":["E5"]},
                state={"东岸队":"简报已公开"})
    return lc.step(b, "提交阶段报告，撤回原主张", 9,
                   notes={"hypotheses":["H1 v2 撤回，E1、E2不足以外推全城，尚不能定因"],
                          "questions":["灰的来源","II 的含义"]})


if __name__ == "__main__":
    print(lc.raw(lc.view(finish(observe(start())))).decode())
