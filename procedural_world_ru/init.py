# SPDX-License-Identifier: MIT
bl_info = {
    "name": "Procedural World — Генератор мира",
    "author": "LAVnuko",
    "version": (1, 0, 2),
    "blender": (5, 3, 1),
    "location": "3D View > N > Мир",
    "description": "Ландшафт, лес, трава, камни и вода из одной плоскости",
    "category": "Object",
}

import bpy
import math
from mathutils import Vector
from bpy.props import EnumProperty, BoolProperty

PREFIX = "PWG 1.0 | "
TAG = "pwg_world_v1"

# Presets: size and detail are intentionally moderate for interactive use.
PRESETS = {
    "ALPINE": dict(label="Горный мир", description="Хвойный лес, скалы, озёра и снег",
        land=((.055,.105,.027),(.19,.25,.072),(.12,.105,.086),(.38,.34,.28),(.27,.22,.115),(.83,.90,.94)),
        water=(.018,.095,.12), height=45.0, wavelength=99., ridges=.44, valley=.31,
        water_on=True, level=5.0, snow=37., trees=.23, grass=.58, rocks=.009, tree_line=36.),
    "FOREST": dict(label="Лес и холмы", description="Зелёные холмы и густой хвойный лес",
        land=((.035,.105,.016),(.16,.28,.052),(.10,.09,.058),(.25,.21,.135),(.29,.22,.105),(.83,.9,.94)),
        water=(.025,.11,.09), height=24., wavelength=75., ridges=.22, valley=.24,
        water_on=True, level=1.8, snow=100., trees=.25, grass=.56, rocks=.018, tree_line=90.),
    "DESERT": dict(label="Пустыня", description="Песчаные дюны и каменистые возвышенности",
        land=((.34,.17,.055),(.78,.50,.20),(.25,.12,.055),(.54,.29,.14),(.64,.4,.17),(.87,.91,.95)),
        water=(.02,.15,.18), height=29., wavelength=73., ridges=.2, valley=.08,
        water_on=False, level=-5., snow=150., trees=0., grass=0., rocks=.025, tree_line=-100.),
    "ARCTIC": dict(label="Арктика", description="Ледяная вода, тёмные скалы и снег",
        land=((.18,.22,.25),(.65,.76,.8),(.085,.12,.15),(.3,.38,.43),(.35,.48,.52),(.90,.95,.99)),
        water=(.035,.20,.29), height=58., wavelength=83., ridges=.79, valley=.26,
        water_on=True, level=6., snow=5., trees=0., grass=0., rocks=.021, tree_line=-100.),
    "VOLCANIC": dict(label="Вулканический мир", description="Базальтовые скалы и светящаяся лава",
        land=((.024,.017,.015),(.085,.044,.035),(.028,.024,.027),(.14,.10,.088),(.16,.047,.016),(.83,.85,.88)),
        water=(.95,.09,.004), height=72., wavelength=82., ridges=1., valley=.45,
        water_on=True, level=9., snow=150., trees=0., grass=0., rocks=.06, tree_line=-100.),
    "ALIEN": dict(label="Другая планета", description="Фиолетовые минералы и бирюзовые водоёмы",
        land=((.075,.022,.13),(.24,.09,.36),(.085,.045,.16),(.34,.21,.40),(.22,.11,.32),(.83,.86,.99)),
        water=(.02,.25,.26), height=57., wavelength=64., ridges=.85, valley=.24,
        water_on=True, level=6., snow=120., trees=0., grass=0., rocks=.045, tree_line=-100.),
}
ENUM = [(k,p["label"],p["description"]) for k,p in PRESETS.items()]

def rgba(color):
    return (*color, 1.0)

def node(tree, kind, label=None):
    n = tree.nodes.new(kind)
    if label: n.label = label
    return n

def put(tree, value, socket):
    if isinstance(value, bpy.types.NodeSocket):
        tree.links.new(value, socket)
    else:
        socket.default_value = value

def setup(tree, n, values):
    for k,v in values.items():
        put(tree, v, n.inputs[k])
    return n

def mathn(tree, op, a, b=None, label=None):
    n=node(tree,"ShaderNodeMath",label); n.operation=op
    put(tree,a,n.inputs[0])
    if b is not None: put(tree,b,n.inputs[1])
    return n.outputs[0]

def vector(tree, x=0., y=0., z=0., label=None):
    return setup(tree,node(tree,"ShaderNodeCombineXYZ",label),{"X":x,"Y":y,"Z":z}).outputs[0]

def separate(tree,v):
    return setup(tree,node(tree,"ShaderNodeSeparateXYZ"),{0:v}).outputs

def vecmath(tree, op, a, b=None, label=None):
    n=node(tree,"ShaderNodeVectorMath",label);n.operation=op
    put(tree,a,n.inputs[0])
    if b is not None: put(tree,b,n.inputs["Scale"] if op=="SCALE" else n.inputs[1])
    return n.outputs["Value"] if op in {"LENGTH","DOT_PRODUCT","DISTANCE"} else n.outputs["Vector"]

def mapn(tree,v,a,b,c=0.,d=1.,smooth=False,label=None):
    n=node(tree,"ShaderNodeMapRange",label); n.clamp=True
    if smooth: n.interpolation_type="SMOOTHSTEP"
    setup(tree,n,{"Value":v,"From Min":a,"From Max":b,"To Min":c,"To Max":d})
    return n.outputs["Result"]

def noise(tree, v, scale, detail=3., rough=.56, label=None):
    n=node(tree,"ShaderNodeTexNoise",label)
    setup(tree,n,{"Vector":v,"Scale":scale,"Detail":detail,"Roughness":rough})
    return n.outputs["Fac"]

def smooth(tree,geom):
    return setup(tree,node(tree,"GeometryNodeSetShadeSmooth","Сгладить поверхность"),{"Geometry":geom}).outputs["Geometry"]

def matnode(tree,geom,mat):
    return setup(tree,node(tree,"GeometryNodeSetMaterial","Назначить материал"),{"Geometry":geom,"Material":mat}).outputs["Geometry"]

def join(tree,*geoms):
    n=node(tree,"GeometryNodeJoinGeometry","Объединить")
    for geom in geoms: put(tree,geom,n.inputs["Geometry"])
    return n.outputs[0]

def switch(tree,kind,test,true,false=None):
    n=node(tree,"GeometryNodeSwitch"); n.input_type=kind
    put(tree,test,n.inputs["Switch"]);put(tree,true,n.inputs["True"])
    if false is not None: put(tree,false,n.inputs["False"])
    return n.outputs[0]

def store(tree,geom,name,val):
    n=node(tree,"GeometryNodeStoreNamedAttribute",name)
    n.data_type="FLOAT";n.domain="POINT"
    return setup(tree,n,{"Geometry":geom,"Name":name,"Value":val}).outputs[0]

def layout(tree):
    # Topological columns make all connections flow left to right.
    ranks={}
    def rank(n):
        if n.name in ranks: return ranks[n.name]
        parents=[l.from_node for s in n.inputs for l in s.links]
        ranks[n.name]=0 if not parents else 1+max(rank(p) for p in parents)
        return ranks[n.name]
    columns={}
    for n in tree.nodes: columns.setdefault(rank(n),[]).append(n)
    for x,ns in columns.items():
        y=0
        for n in ns:
            n.location=(x*240,y);n.width=194
            visible=sum(1 for s in n.inputs if s.enabled and not s.hide)
            outputs=sum(1 for s in n.outputs if s.enabled and not s.hide)
            inline_extra=sum(2 for s in n.inputs if s.enabled and not s.is_linked and s.type=="VECTOR")
            y-=max(135,95+22*(visible+outputs+inline_extra))
    for n in tree.nodes: n.select=False

def group(name):
    g=bpy.data.node_groups.new(PREFIX+name,"GeometryNodeTree")
    return g

def socket(g,name,typ="NodeSocketFloat",default=None,mi=None,ma=None,desc="",output=False):
    s=g.interface.new_socket(name=name,in_out="OUTPUT" if output else "INPUT",socket_type=typ)
    if default is not None: s.default_value=default
    if mi is not None:s.min_value=mi
    if ma is not None:s.max_value=ma
    if desc:s.description=desc
    return s

def group_io(g):
    return node(g,"NodeGroupInput"),node(g,"NodeGroupOutput")

def groupnode(tree,g,label):
    n=node(tree,"GeometryNodeGroup",label);n.node_tree=g;return n

# -------------------------- Shader materials --------------------------
def material(name,base):
    m=bpy.data.materials.new(PREFIX+name);m.use_nodes=True;m.diffuse_color=rgba(base)
    nt=m.node_tree; nt.nodes.clear()
    out=node(nt,"ShaderNodeOutputMaterial");p=node(nt,"ShaderNodeBsdfPrincipled")
    put(nt,p.outputs["BSDF"],out.inputs["Surface"]);p.inputs["Base Color"].default_value=rgba(base)
    p.inputs["Roughness"].default_value=.8
    return m,nt,p

def shader_position(nt):
    return node(nt,"ShaderNodeNewGeometry").outputs["Position"]

def mix(nt,f,a,b,label=None):
    n=node(nt,"ShaderNodeMixRGB",label);n.blend_type="MIX"
    return setup(nt,n,{0:f,1:a,2:b}).outputs[0]

def attr(nt,name):
    n=node(nt,"ShaderNodeAttribute",name);n.attribute_name=name;return n.outputs["Fac"]

def bump(nt,p,height,strength=.3,distance=.15):
    n=node(nt,"ShaderNodeBump")
    setup(nt,n,{"Strength":strength,"Distance":distance,"Height":height})
    put(nt,n.outputs["Normal"],p.inputs["Normal"])

def cached_mat(name):
    return bpy.data.materials.get(PREFIX+name)

def terrain_material(key):
    name="Земля • "+PRESETS[key]["label"];old=cached_mat(name)
    if old:return old
    a,b,c,d,shore,snow=PRESETS[key]["land"]
    m,nt,p=material(name,a);pos=shader_position(nt)
    fine=noise(nt,pos,1.45,4.,.68,"Мелкие детали")
    broad=noise(nt,pos,.18,5.,.68,"Цвет грунта")
    ground=mix(nt,broad,rgba(a),rgba(b),"Грунт")
    rock=mix(nt,fine,rgba(c),rgba(d),"Каменная порода")
    color=mix(nt,attr(nt,"pwg_rock"),ground,rock,"Крутые склоны")
    color=mix(nt,attr(nt,"pwg_shore"),color,rgba(shore),"Берег")
    color=mix(nt,attr(nt,"pwg_snow"),color,rgba(snow),"Снег по высоте")
    put(nt,color,p.inputs["Base Color"]);bump(nt,p,fine,.33,.25)
    p.inputs["Roughness"].default_value=.86
    layout(nt);return m

def water_material(key):
    name="Вода • "+PRESETS[key]["label"];old=cached_mat(name)
    if old:return old
    c=PRESETS[key]["water"];m,nt,p=material(name,c)
    pos=shader_position(nt);f=noise(nt,pos,1.8,3.,.64,"Рябь")
    if key=="VOLCANIC":
        v=noise(nt,pos,.26,4.,.6,"Горячие потоки")
        color=mix(nt,v,(.045,.004,.001,1), (1.,.19,.008,1),"Лавовые прожилки")
        put(nt,color,p.inputs["Base Color"]);put(nt,color,p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value=2.7;p.inputs["Roughness"].default_value=.52
        bump(nt,p,f,.3,.26)
    else:
        p.inputs["Roughness"].default_value=.16
        p.inputs["IOR"].default_value=1.333
        p.inputs["Transmission Weight"].default_value=.23
        bump(nt,p,f,.21,.075)
    layout(nt);return m

def natural_material(name,a,b,rough=.82,strength=.2,scale=3.):
    old=cached_mat(name)
    if old:return old
    m,nt,p=material(name,a);f=noise(nt,shader_position(nt),scale,3.,.68)
    put(nt,mix(nt,f,rgba(a),rgba(b)),p.inputs["Base Color"])
    bump(nt,p,f,strength,.06);p.inputs["Roughness"].default_value=rough
    layout(nt);return m

def rock_material(key):
    a,b,c,d,_,_=PRESETS[key]["land"]
    return natural_material("Валуны • "+PRESETS[key]["label"],c,d,.87,.35,1.4)

# -------------------------- Geometry subgroups -------------------------
def transform(tree,geom,translation=(0,0,0),rotation=(0,0,0),scale=(1,1,1)):
    return setup(tree,node(tree,"GeometryNodeTransform"),{"Geometry":geom,"Translation":translation,"Rotation":rotation,"Scale":scale}).outputs[0]

def cone(tree,r0,r1,h,verts=12):
    return setup(tree,node(tree,"GeometryNodeMeshCone"),{"Vertices":verts,"Radius Top":r1,"Radius Bottom":r0,"Depth":h}).outputs[0]

def assets():
    name=PREFIX+"Процедурные модели";g=bpy.data.node_groups.get(name)
    if g:return g
    g=group("Процедурные модели")
    socket(g,"Камень","NodeSocketMaterial")
    for n in ("Ель","Трава","Валун"):socket(g,n,"NodeSocketGeometry",output=True)
    gi,go=group_io(g)
    bark=natural_material("Кора",(.065,.033,.014),(.20,.105,.047),.92,.31,4.)
    needles=[natural_material("Хвоя "+str(i),a,b,.83,.24,3.2) for i,(a,b) in enumerate([
        ((.012,.042,.013),(.047,.13,.028)),((.018,.061,.018),(.083,.17,.041)),((.02,.067,.018),(.10,.20,.048))],1)]
    grass=natural_material("Трава",(.035,.11,.011),(.24,.36,.055),.83,.15,5.)
    trunk=matnode(g,transform(g,cone(g,.19,.04,5.15,9),translation=(0,0,-.28)),bark)
    layers=[]
    # Overlapping tapered crowns, not a billboard; actual geometry is instanced.
    for i,(rad,height,bottom) in enumerate([(1.37,2.0,.65),(1.25,1.92,1.35),(1.04,1.8,2.12),(.83,1.65,2.9),(.59,1.48,3.64),(.34,1.2,4.37)]):
        crown=cone(g,rad,.025,height,11+i%3)
        crown=transform(g,crown,translation=(.055*math.sin(i*2),.05*math.cos(i*3),bottom),rotation=(0,.026*math.sin(i),i*.39))
        layers.append(matnode(g,crown,needles[i%3]))
    crown_geo=join(g,*layers)
    cp=node(g,"GeometryNodeInputPosition").outputs[0]
    cn=node(g,"ShaderNodeTexNoise","Неровные края ветвей")
    cn.inputs["Scale"].default_value=2.8;cn.inputs["Detail"].default_value=2.
    put(g,cp,cn.inputs["Vector"])
    coff=vecmath(g,"SCALE",vecmath(g,"SUBTRACT",cn.outputs["Color"],(.5,.5,.5)),.46)
    crown_geo=setup(g,node(g,"GeometryNodeSetPosition"),{"Geometry":crown_geo,"Offset":coff}).outputs[0]
    put(g,join(g,trunk,crown_geo),go.inputs["Ель"])
    blades=[]
    for i,(ang,tilt,h) in enumerate([(0,.26,.55),(1.26,.43,.42),(2.52,.35,.6),(3.78,.53,.39),(5.04,.35,.49)]):
        blade=cone(g,.055,0.,h,3)
        blade=transform(g,blade,translation=(math.cos(ang)*.085,math.sin(ang)*.085,-.045),rotation=(math.sin(ang)*tilt,math.cos(ang)*tilt,ang))
        blades.append(blade)
    put(g,matnode(g,join(g,*blades),grass),go.inputs["Трава"])
    rock=setup(g,node(g,"GeometryNodeMeshIcoSphere"),{"Radius":1.0,"Subdivisions":2}).outputs["Mesh"]
    rock=transform(g,rock,translation=(0,0,.28),scale=(1.1,.82,.64))
    pos=node(g,"GeometryNodeInputPosition").outputs[0]
    nn=node(g,"ShaderNodeTexNoise","Неровности камня")
    nn.inputs["Scale"].default_value=2.2;nn.inputs["Detail"].default_value=2.
    put(g,pos,nn.inputs["Vector"])
    off=vecmath(g,"SCALE",vecmath(g,"SUBTRACT",nn.outputs["Color"],(.5,.5,.5)),.44)
    rock=setup(g,node(g,"GeometryNodeSetPosition"),{"Geometry":rock,"Offset":off}).outputs[0]
    put(g,matnode(g,rock,gi.outputs["Камень"]),go.inputs["Валун"])
    layout(g);return g

def relief():
    name=PREFIX+"Рельеф";g=bpy.data.node_groups.get(name)
    if g:return g
    g=group("Рельеф")
    socket(g,"Сетка","NodeSocketGeometry");socket(g,"Высота",default=64.)
    socket(g,"Масштаб",default=87.);socket(g,"Скалистость",default=.7)
    socket(g,"Долина",default=.32);socket(g,"Размер",default=240.)
    socket(g,"Seed","NodeSocketInt",default=1)
    socket(g,"Поверхность","NodeSocketGeometry",output=True)
    gi,go=group_io(g);a=gi.outputs
    pos=node(g,"GeometryNodeInputPosition","Координаты плоскости").outputs[0]
    scale=mathn(g,"DIVIDE",1.,a["Масштаб"])
    seed=mathn(g,"MULTIPLY",a["Seed"],13.71)
    p=vecmath(g,"ADD",pos,vector(g,seed,mathn(g,"MULTIPLY",seed,.63),mathn(g,"MULTIPLY",seed,.17)))
    f=noise(g,p,scale,3.2,.57,"Крупные холмы")
    base=mapn(g,f,.28,.73,-.23,1.0,False,"Высотный профиль")
    hf=noise(g,p,mathn(g,"MULTIPLY",scale,2.5),4.5,.69,"Горные хребты")
    ridged=mathn(g,"SUBTRACT",1.,mathn(g,"ABSOLUTE",mathn(g,"SUBTRACT",mathn(g,"MULTIPLY",hf,2.),1.)))
    ridged=mathn(g,"POWER",ridged,3.)
    high=mapn(g,f,.43,.69,0.,1.,True)
    ridge=mathn(g,"MULTIPLY",mathn(g,"MULTIPLY",mathn(g,"MULTIPLY",ridged,high),a["Скалистость"]),.45)
    hf2=noise(g,p,mathn(g,"MULTIPLY",scale,8.),3.5,.7,"Мелкие каменные детали")
    detail=mathn(g,"MULTIPLY",mathn(g,"SUBTRACT",hf2,.5),mathn(g,"ADD",.025,mathn(g,"MULTIPLY",a["Скалистость"],.085)))
    dist=vecmath(g,"LENGTH",pos)
    basin=mapn(g,dist,0.,mathn(g,"MULTIPLY",a["Размер"],.48),1.,0.,True,"Центральная долина")
    basin=mathn(g,"MULTIPLY",basin,a["Долина"])
    z=mathn(g,"MULTIPLY",mathn(g,"SUBTRACT",mathn(g,"ADD",mathn(g,"ADD",base,ridge),detail),basin),a["Высота"])
    surface=setup(g,node(g,"GeometryNodeSetPosition","Смещение по Z"),{"Geometry":a["Сетка"],"Offset":vector(g,z=z)}).outputs[0]
    put(g,smooth(g,surface),go.inputs[0]);layout(g);return g

def rand(tree,lo,hi,seed):
    n=node(tree,"FunctionNodeRandomValue");n.data_type="FLOAT"
    # Enabled sockets are robust to duplicated Min/Max labels across data types.
    for name,val in (("Min",lo),("Max",hi)):
        put(tree,val,next(s for s in n.inputs if s.name==name and s.enabled))
    put(tree,seed,n.inputs["Seed"])
    return next(s for s in n.outputs if s.enabled)

def scatter_group():
    name=PREFIX+"Распределение объектов";g=bpy.data.node_groups.get(name)
    if g:return g
    g=group("Распределение объектов")
    socket(g,"Поверхность","NodeSocketGeometry")
    socket(g,"Модель","NodeSocketGeometry")
    socket(g,"Плотность",default=.1)
    socket(g,"Маска",default=1.)
    socket(g,"Seed","NodeSocketInt",default=0)
    socket(g,"Мин. масштаб",default=.7)
    socket(g,"Макс. масштаб",default=1.3)
    socket(g,"Объекты","NodeSocketGeometry",output=True)
    gi,go=group_io(g);a=gi.outputs
    density=mathn(g,"MULTIPLY",a["Плотность"],a["Маска"])
    d=setup(g,node(g,"GeometryNodeDistributePointsOnFaces","Случайные точки"),{"Mesh":a["Поверхность"],"Density":density,"Seed":a["Seed"]})
    angle=rand(g,0.,math.tau,mathn(g,"ADD",a["Seed"],71))
    scale=rand(g,a["Мин. масштаб"],a["Макс. масштаб"],mathn(g,"ADD",a["Seed"],109))
    inst=setup(g,node(g,"GeometryNodeInstanceOnPoints","Экономные экземпляры"),{"Points":d.outputs["Points"],"Instance":a["Модель"],"Rotation":vector(g,z=angle),"Scale":scale})
    put(g,inst.outputs[0],go.inputs[0]);layout(g);return g

# -------------------------- World generator ---------------------------
PARAMS = [
    ("Размер X", "NodeSocketFloat", 240., 10., 1000., "Ширина сетки в локальных единицах объекта"),
    ("Размер Y", "NodeSocketFloat", 240., 10., 1000., "Длина сетки в локальных единицах объекта"),
    ("Детализация", "NodeSocketInt", 181, 17, 401, "Число вершин сетки по каждой оси"),
    ("Seed", "NodeSocketInt", 12, 0, 100000, "Случайный вариант рельефа и растительности"),
    ("Высота гор", "NodeSocketFloat", 64., 0., 250., "Амплитуда рельефа"),
    ("Масштаб рельефа", "NodeSocketFloat", 87., 3., 500., "Больше — более протяжённые холмы"),
    ("Скалистость", "NodeSocketFloat", .72, 0., 1., "Выраженность хребтов и мелких деталей"),
    ("Глубина долины", "NodeSocketFloat", .32, 0., .8, "Понижение в центре мира"),
    ("Водоёмы", "NodeSocketBool", True, None, None, "Добавить плоскость воды или лавы"),
    ("Уровень воды", "NodeSocketFloat", 8.5, -100., 200., "Высота поверхности воды или лавы"),
    ("Линия снега", "NodeSocketFloat", 43., -50., 300., "Высота начала снежного покрытия"),
    ("Плотность деревьев", "NodeSocketFloat", .13, 0., .6, "Максимальная плотность на квадратную единицу"),
    ("Граница леса", "NodeSocketFloat", 34., -100., 300., "Выше этой линии лес постепенно исчезает"),
    ("Размер деревьев", "NodeSocketFloat", 1., .1, 5., "Масштаб хвойных деревьев"),
    ("Плотность травы", "NodeSocketFloat", .34, 0., 2., "Плотность пучков травы"),
    ("Плотность камней", "NodeSocketFloat", .026, 0., .25, "Плотность валунов"),
    ("Материал земли", "NodeSocketMaterial", None, None, None, "Процедурная земля"),
    ("Материал воды", "NodeSocketMaterial", None, None, None, "Вода или лава"),
    ("Материал камней", "NodeSocketMaterial", None, None, None, "Валуны"),
]
def world_group():
    name=PREFIX+"Генератор мира";g=bpy.data.node_groups.get(name)
    if g:return g
    g=group("Генератор мира");g.is_modifier=True
    socket(g,"Геометрия","NodeSocketGeometry")
    for spec in PARAMS:socket(g,*spec)
    for name,default in [("Внутренний масштаб",(1.,1.,1.)),("Центр плоскости",(0.,0.,0.))]:
        s=socket(g,name,"NodeSocketVector",default)
        s.hide_in_modifier=True
    socket(g,"Геометрия","NodeSocketGeometry",output=True)
    gi,go=group_io(g);a=gi.outputs
    grid=setup(g,node(g,"GeometryNodeMeshGrid","Сетка из одной плоскости"),{"Size X":a["Размер X"],"Size Y":a["Размер Y"],"Vertices X":a["Детализация"],"Vertices Y":a["Детализация"]})
    rg=groupnode(g,relief(),"Генерация рельефа")
    setup(g,rg,{"Сетка":grid.outputs["Mesh"],"Высота":a["Высота гор"],"Масштаб":a["Масштаб рельефа"],"Скалистость":a["Скалистость"],"Долина":a["Глубина долины"],"Размер":mathn(g,"MINIMUM",a["Размер X"],a["Размер Y"]),"Seed":a["Seed"]})
    terrain=rg.outputs[0]
    pos=node(g,"GeometryNodeInputPosition").outputs[0];z=separate(g,pos)["Z"]
    normal=node(g,"GeometryNodeInputNormal").outputs[0];nz=separate(g,normal)["Z"]
    stone=mapn(g,nz,.33,.78,1.,0.,True,"Крутые склоны")
    snow=mathn(g,"MULTIPLY",mapn(g,z,a["Линия снега"],mathn(g,"ADD",a["Линия снега"],8),0.,1.,True),mapn(g,nz,.28,.74,0.,1.))
    above=mathn(g,"SUBTRACT",z,a["Уровень воды"])
    shore=switch(g,"FLOAT",a["Водоёмы"],mapn(g,above,.15,2.8,1.,0.,True),0.)
    terrain=store(g,terrain,"pwg_rock",stone);terrain=store(g,terrain,"pwg_snow",snow);terrain=store(g,terrain,"pwg_shore",shore)
    terrain=matnode(g,terrain,a["Материал земли"])
    # Field-based habitat masks evaluated on the displaced land.
    dry=switch(g,"FLOAT",a["Водоёмы"],mapn(g,above,.55,2.1,0.,1.,True),1.)
    gentle=mapn(g,nz,.42,.82,0.,1.,True,"Пологие склоны")
    below=mapn(g,z,mathn(g,"SUBTRACT",a["Граница леса"],7.),a["Граница леса"],1.,0.,True)
    patch=noise(g,pos,.075,2.,.56,"Лесные пятна")
    forest=mapn(g,patch,.33,.64,.04,1.,True)
    notsnow=mathn(g,"SUBTRACT",1.,snow)
    plant=mathn(g,"MULTIPLY",mathn(g,"MULTIPLY",dry,gentle),notsnow)
    treemask=mathn(g,"MULTIPLY",mathn(g,"MULTIPLY",plant,below),forest)
    grassmask=mathn(g,"MULTIPLY",plant,mapn(g,patch,.28,.72,.9,.22,True))
    rockmask=mathn(g,"MULTIPLY",mathn(g,"MULTIPLY",dry,mapn(g,nz,.35,.7,0.,1.)),mathn(g,"SUBTRACT",1.,mathn(g,"MULTIPLY",snow,.9)))
    models=groupnode(g,assets(),"Встроенные модели")
    put(g,a["Материал камней"],models.inputs["Камень"])
    scatter=scatter_group()
    outputs=[]
    for label,asset,density,mask,seed_offset,lo,hi in [
        ("Хвойный лес","Ель","Плотность деревьев",treemask,0,mathn(g,"MULTIPLY",a["Размер деревьев"],.63),mathn(g,"MULTIPLY",a["Размер деревьев"],1.42)),
        ("Трава","Трава","Плотность травы",grassmask,23,.55,1.35),
        ("Камни","Валун","Плотность камней",rockmask,53,.19,1.65)]:
        n=groupnode(g,scatter,label)
        setup(g,n,{"Поверхность":terrain,"Модель":models.outputs[asset],"Плотность":a[density],"Маска":mask,"Seed":mathn(g,"ADD",a["Seed"],seed_offset),"Мин. масштаб":lo,"Макс. масштаб":hi})
        outputs.append(n.outputs[0])
    water=setup(g,node(g,"GeometryNodeMeshGrid","Плоскость воды"),{"Size X":a["Размер X"],"Size Y":a["Размер Y"],"Vertices X":2,"Vertices Y":2}).outputs[0]
    water=transform(g,water,translation=vector(g,z=a["Уровень воды"]))
    water=matnode(g,water,a["Материал воды"])
    water=switch(g,"GEOMETRY",a["Водоёмы"],water)
    put(g,transform(g,join(g,terrain,water,*outputs),translation=a["Центр плоскости"],scale=a["Внутренний масштаб"]),go.inputs[0])
    layout(g);return g

def modifier_of(obj):
    if obj and obj.type=="MESH":
        for m in obj.modifiers:
            if m.type=="NODES" and m.node_group and m.node_group.name.startswith(PREFIX+"Генератор мира"):return m
    return None

def inputs(mod):
    return {s.name:s for s in mod.node_group.interface.items_tree if s.item_type=="SOCKET" and s.in_out=="INPUT"}

def rna_input(mod, identifier):
    props = getattr(mod, "properties", None)
    container = getattr(props, "inputs", None)
    if container is None:
        container = getattr(mod, "inputs", None)
    return getattr(container, identifier, None) if container is not None else None

def assign(mod,name,value):
    sid=inputs(mod)[name].identifier
    socket=rna_input(mod,sid)
    if socket is not None:
        if not hasattr(socket,"value") or getattr(socket,"type",None) in {"ATTRIBUTE","FALLBACK"}:
            socket.type="VALUE"
            socket=rna_input(mod,sid)
        socket.value=value
    else:
        mod[sid]=value

def read(mod,name):
    s=inputs(mod)[name]
    socket=rna_input(mod,s.identifier)
    if socket is not None:
        return getattr(socket,"value",s.default_value)
    return mod.get(s.identifier,s.default_value)

def apply_preset(obj,key,initialize=False):
    mod=modifier_of(obj);p=PRESETS[key]
    factor=1. if initialize else max(.06,min(4.,min(float(read(mod,"Размер X")),float(read(mod,"Размер Y")))/240.))
    values={
        "Высота гор":p["height"]*factor,"Масштаб рельефа":max(3.,p["wavelength"]*factor),"Скалистость":p["ridges"],
        "Глубина долины":p["valley"],"Водоёмы":p["water_on"],"Уровень воды":p["level"]*factor,
        "Линия снега":p["snow"]*factor,"Плотность деревьев":p["trees"],"Граница леса":p["tree_line"]*factor,
        "Плотность травы":p["grass"],"Плотность камней":p["rocks"],
        "Материал земли":terrain_material(key),"Материал воды":water_material(key),"Материал камней":rock_material(key)}
    if initialize: values.update({"Размер X":240.,"Размер Y":240.,"Детализация":181,"Seed":12,"Размер деревьев":1.,"Внутренний масштаб":(1.,1.,1.),"Центр плоскости":(0.,0.,0.)})
    for n,v in values.items():assign(mod,n,v)
    obj["pwg_biome"]=key;obj.update_tag()

def new_world(context,key):
    mesh=bpy.data.meshes.new("PWG • Исходная плоскость")
    mesh.from_pydata([(-120,-120,0),(120,-120,0),(120,120,0),(-120,120,0)],[],[(0,1,2,3)])
    mesh.update()
    obj=bpy.data.objects.new("Мир • "+PRESETS[key]["label"],mesh)
    context.collection.objects.link(obj);obj.location=context.scene.cursor.location
    mod=obj.modifiers.new("Процедурный мир","NODES");mod.node_group=world_group()
    obj[TAG]=True
    apply_preset(obj,key,True)
    for other in context.selected_objects: other.select_set(False)
    obj.select_set(True);context.view_layer.objects.active=obj
    return obj

def frame_world(context,obj):
    if context.area and context.area.type=="VIEW_3D":
        for region in context.area.regions:
            if region.type=="WINDOW":
                try:
                    with context.temp_override(region=region):bpy.ops.view3d.view_selected(use_all_regions=False)
                except RuntimeError:pass
                break

def preview_setup(context,obj):
    context.view_layer.update()
    scene=context.scene;mod=modifier_of(obj)
    size=max(float(read(mod,"Размер X")),float(read(mod,"Размер Y")))
    h=float(read(mod,"Высота гор")); center=obj.matrix_world.translation.copy()
    center=obj.matrix_world @ Vector(read(mod,"Центр плоскости"))
    collection=bpy.data.collections.new("PWG • Камера и свет")
    scene.collection.children.link(collection)
    camera=bpy.data.objects.new("PWG • Камера",bpy.data.cameras.new("PWG • Камера"))
    collection.objects.link(camera)
    camera.location=center+Vector((size*.83,-size*1.12,size*.57+h*.45))
    target=center+Vector((0,0,h*.24))
    camera.rotation_euler=(target-camera.location).to_track_quat("-Z","Y").to_euler()
    camera.data.lens=33.;camera.data.clip_end=max(2000.,size*15);scene.camera=camera
    sun=bpy.data.objects.new("PWG • Солнце",bpy.data.lights.new("PWG • Солнце","SUN"))
    collection.objects.link(sun);sun.rotation_euler=(math.radians(28),math.radians(-34),math.radians(-28))
    sun.data.energy=2.4;sun.data.angle=math.radians(12)
    world=bpy.data.worlds.new("PWG • Дневное небо");world.use_nodes=True
    nt=world.node_tree;nt.nodes.clear()
    bg=node(nt,"ShaderNodeBackground");sky=node(nt,"ShaderNodeTexSky")
    # Sky enum names differ across Blender releases.
    for sky_mode in ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING", "HOSEK_WILKIE", "PREETHAM"):
        try:
            sky.sky_type=sky_mode
            break
        except (TypeError, ValueError, AttributeError):
            continue
    for attr,val in (("sun_disc",False),("sun_elevation",math.radians(34)),("sun_rotation",math.radians(140))):
        try:
            setattr(sky,attr,val)
        except (TypeError, ValueError, AttributeError, RuntimeError):
            pass
    bg.inputs["Strength"].default_value=.35
    out=node(nt,"ShaderNodeOutputWorld");put(nt,sky.outputs["Color"],bg.inputs["Color"]);put(nt,bg.outputs["Background"],out.inputs["Surface"])
    scene.world=world
    return camera

class PWG_OT_create(bpy.types.Operator):
    bl_idname="pwg.create_world";bl_label="Создать мир";bl_description="Создать новый независимый процедурный ландшафт";bl_options={"REGISTER","UNDO"}
    @classmethod
    def poll(cls,context):return context.mode=="OBJECT"
    def execute(self,context):
        obj=new_world(context,context.scene.pwg_preset)
        if context.scene.pwg_preview:preview_setup(context,obj)
        context.view_layer.update();frame_world(context,obj)
        self.report({"INFO"},"Мир создан. Настройки доступны во вкладке «Мир».")
        return {"FINISHED"}

class PWG_OT_apply_plane(bpy.types.Operator):
    bl_idname="pwg.apply_plane";bl_label="На выбранную плоскость";bl_description="Добавить генератор к выбранному плоскому мешу. Результат заменяет визуальную сетку модификатором; плоскость меньше 10 ед. получает размер 240×240";bl_options={"REGISTER","UNDO"}
    @classmethod
    def poll(cls,context):
        return context.mode=="OBJECT" and context.object is not None and context.object.type=="MESH" and not modifier_of(context.object)
    def execute(self,context):
        obj=context.object
        if len(obj.data.vertices)<4:
            self.report({"ERROR"},"Выберите плоский меш не менее чем с 4 вершинами.")
            return {"CANCELLED"}
        coords=[v.co for v in obj.data.vertices]
        xs=[v.x for v in coords];ys=[v.y for v in coords];zs=[v.z for v in coords]
        w=max(xs)-min(xs);d=max(ys)-min(ys)
        if w<.01 or d<.01 or max(zs)-min(zs)>max(w,d)*.01:
            self.report({"ERROR"},"Нужна плоскость в локальной плоскости XY.")
            return {"CANCELLED"}
        # Use real dimensions, compensate object scaling without editing the original mesh.
        scale=obj.matrix_world.to_scale()
        if min(scale)<.0001:
            self.report({"ERROR"},"Масштаб объекта не должен быть нулевым.")
            return {"CANCELLED"}
        w*=scale.x;d*=scale.y
        if max(w,d)<10.: w=d=240.
        mod=obj.modifiers.new("Процедурный мир","NODES");mod.node_group=world_group()
        obj[TAG]=True;apply_preset(obj,context.scene.pwg_preset,True)
        assign(mod,"Размер X",max(10.,min(1000.,w)))
        assign(mod,"Размер Y",max(10.,min(1000.,d)))
        assign(mod,"Внутренний масштаб",(1./scale.x,1./scale.y,1./scale.z))
        assign(mod,"Центр плоскости",((max(xs)+min(xs))*.5,(max(ys)+min(ys))*.5,(max(zs)+min(zs))*.5))
        apply_preset(obj,context.scene.pwg_preset)
        if context.scene.pwg_preview:preview_setup(context,obj)
        obj.update_tag();context.view_layer.update();frame_world(context,obj)
        self.report({"INFO"},"Генератор добавлен; исходный меш сохранён.")
        return {"FINISHED"}

class PWG_OT_preset(bpy.types.Operator):
    bl_idname="pwg.apply_preset";bl_label="Применить биом";bl_description="Заменить параметры рельефа, растительности и материалов, сохранив размер и Seed";bl_options={"REGISTER","UNDO"}
    @classmethod
    def poll(cls,c):return c.mode=="OBJECT" and modifier_of(c.object) is not None
    def execute(self,c):
        apply_preset(c.object,c.scene.pwg_preset);c.view_layer.update()
        return {"FINISHED"}

class PWG_OT_seed(bpy.types.Operator):
    bl_idname="pwg.next_seed";bl_label="Новый вариант";bl_description="Изменить Seed, сохранив остальные настройки";bl_options={"REGISTER","UNDO"}
    @classmethod
    def poll(cls,c):return c.mode=="OBJECT" and modifier_of(c.object) is not None
    def execute(self,c):
        m=modifier_of(c.object);assign(m,"Seed",(int(read(m,"Seed"))+1)%100001);c.object.update_tag();c.view_layer.update();return {"FINISHED"}

class PWG_OT_preview(bpy.types.Operator):
    bl_idname="pwg.preview_setup";bl_label="Добавить камеру и свет";bl_description="Создать камеру и солнце для выбранного мира; назначить камеру и дневное окружение активными";bl_options={"REGISTER","UNDO"}
    @classmethod
    def poll(cls,c):return c.mode=="OBJECT" and modifier_of(c.object) is not None
    def execute(self,c):
        preview_setup(c,c.object);self.report({"INFO"},"Камера, солнце и дневное небо созданы. F12 — рендер.")
        return {"FINISHED"}

class PWG_PT_panel(bpy.types.Panel):
    bl_idname="PWG_PT_panel";bl_label="Процедурный мир";bl_space_type="VIEW_3D";bl_region_type="UI";bl_category="Мир"
    def draw(self,context):
        l=self.layout;s=context.scene
        l.prop(s,"pwg_preset",text="Биом")
        l.prop(s,"pwg_preview",text="Камера и свет при создании")
        l.operator("pwg.create_world",icon="WORLD")
        l.operator("pwg.apply_plane",icon="MESH_PLANE")
        m=modifier_of(context.object)
        if not m:
            l.label(text="Выберите созданный мир для настройки.");return
        l.separator()
        row=l.row(align=True);row.operator("pwg.apply_preset");row.operator("pwg.next_seed",icon="FILE_REFRESH")
        inp=inputs(m)
        def section(title,names):
            box=l.box();box.label(text=title)
            for name in names:
                sid=inp[name].identifier
                socket=rna_input(m,sid)
                if socket is not None:
                    if hasattr(socket,"value"):
                        box.prop(socket,"value",text=name)
                    else:
                        box.label(text=name+": настройте в модификаторе")
                else:
                    box.prop(m,'["'+sid+'"]',text=name)
        section("Размер и рельеф",["Размер X","Размер Y","Детализация","Seed","Высота гор","Масштаб рельефа","Скалистость","Глубина долины"])
        section("Вода и снег",["Водоёмы","Уровень воды","Линия снега"])
        section("Растительность и камни",["Плотность деревьев","Граница леса","Размер деревьев","Плотность травы","Плотность камней"])
        l.operator("pwg.preview_setup",icon="CAMERA_DATA")
        l.label(text="Материалы: в модификаторе.")
        l.label(text="Рендер: F12")

CLASSES=(PWG_OT_create,PWG_OT_apply_plane,PWG_OT_preset,PWG_OT_seed,PWG_OT_preview,PWG_PT_panel)
def register():
    for c in CLASSES:bpy.utils.register_class(c)
    bpy.types.Scene.pwg_preset=EnumProperty(name="Биом",items=ENUM,default="ALPINE")
    bpy.types.Scene.pwg_preview=BoolProperty(name="Добавить камеру и свет",default=False)
def unregister():
    del bpy.types.Scene.pwg_preview
    del bpy.types.Scene.pwg_preset
    for c in reversed(CLASSES):bpy.utils.unregister_class(c)

if __name__=="__main__":register()
