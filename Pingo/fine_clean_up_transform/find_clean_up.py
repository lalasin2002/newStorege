# -*- coding: utf-8 -*-
import maya.cmds as cmds
import maya.OpenMayaUI as omui

import  pprint , json , os, io
version_str = cmds.about(apiVersion=True)

if version_str >= 20250000:
    from shiboken6 import wrapInstance
else:
    from shiboken2 import wrapInstance


try:
    from PySide6.QtWidgets import QApplication, QFileDialog
    from PySide6 import QtCore, QtWidgets, QtUiTools, QtGui 
except:
    from PySide2.QtWidgets import QApplication, QFileDialog
    from PySide2 import QtCore, QtWidgets, QtUiTools, QtGui 

current_path = __file__
current_folderPath = os.path.abspath(os.path.dirname(current_path))
ui_name = "find_clean_up.ui"
ui_path = os.path.join(current_folderPath , ui_name)
prev_map = "_prev.json"
prev_map_path = os.path.join(current_folderPath , prev_map)



def maya_main_window():
    maya_main_window_ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(maya_main_window_ptr), QtWidgets.QWidget)

class DesignerUI(QtWidgets.QDialog):
    def __init__(self , parent = maya_main_window()):
        super(DesignerUI, self ).__init__(parent)
        self.ui = None

        
        self.root_path = None
        self.select = None
        self.items = []

        self.task_attrs = ("translate" , "rotate" , "scale")
        self.check_attr_value_task = {"translate" : 0 , "rotate" : 0 , "scale" : 1}
        self.axis = "XYZ"
        self.option = {
            "translateX": False,
            "translateY": False,
            "translateZ": False,

            "rotateX": False,
            "rotateY": False,
            "rotateZ": False,

            "scaleX": False,
            "scaleY": False,
            "scaleZ": False,

            "hasHistory": False,
            "same_name" : False
        }
        self._prevData ={}
        self._prevMap = [
            ("hasHistory"   , "isHistory_cbx"    , "isChecked" , "setChecked" , True),
            ("same_name"    , "same_name_cbx"    , "isChecked" , "setChecked" , True),

            ("translateX"   , "translateX_cbx"   , "isChecked" , "setChecked" , True),
            ("translateY"   , "translateY_cbx"   , "isChecked" , "setChecked" , True),
            ("translateZ"   , "translateZ_cbx"   , "isChecked" , "setChecked" , True),
            ("translateAll" , "translateAll_cbx" , "isChecked" , "setChecked" , True),

            ("rotateX"      , "rotateX_cbx"      , "isChecked" , "setChecked" , True),
            ("rotateY"      , "rotateY_cbx"      , "isChecked" , "setChecked" , True),
            ("rotateZ"      , "rotateZ_cbx"      , "isChecked" , "setChecked" , True),
            ("rotateAll"    , "rotateAll_cbx"    , "isChecked" , "setChecked" , True),

            ("scaleX"       , "scaleX_cbx"       , "isChecked" , "setChecked" , True),
            ("scaleY"       , "scaleY_cbx"       , "isChecked" , "setChecked" , True),
            ("scaleZ"       , "scaleZ_cbx"       , "isChecked" , "setChecked" , True),
            ("scaleAll"     , "scaleAll_cbx"     , "isChecked" , "setChecked" , True),
        ]
        self.setWindowTitle("find_clean_upUI")
        self.init_ui(current_folderPath , ui_path)
        self.connect_widget()
        self.setup_icon()
        self.load_prev_map()



    def connect_widget(self):

        self.ui.refresh_define_btn.clicked.connect(lambda : self.ui.define_path_le.setText(""))
        self.ui.define_btn.clicked.connect(lambda :  self.define_root())
        self.ui.fine_btn.clicked.connect(lambda : self.check_option())
        self.ui.fine_btn.clicked.connect(lambda : self.get_childs())
        #self.ui.fine_btn.clicked.connect(lambda : self.organize_type_items(self.items ))

        self.ui.fine_btn.clicked.connect(lambda : self.organize_is_dag_items(self.items))
        self.ui.fine_btn.clicked.connect(lambda : self.organize_option_has_history(self.items , self.option["hasHistory"]))
        self.ui.fine_btn.clicked.connect(lambda : self.organize_option_attr_items(self.items))
        self.ui.fine_btn.clicked.connect(lambda : self.organize_same_name_items(self.items ,self.option["same_name"] ))
        self.ui.fine_btn.clicked.connect(lambda : self.upload_listWidget(self.items))
        #self.ui.fine_btn.clicked.connect(lambda : pprint.pprint(self.items))

        self.ui.items_listWidget.itemSelectionChanged.connect(self.select_in_listWidget_Items)

        self.ui.fine_btn.clicked.connect(self.toggle_all_select)
        self.ui.all_select_btn.clicked.connect(self.toggle_all_select)
        self.ui.refresh_listwidget_btn.clicked.connect(self.ui.items_listWidget.clear)



    def define_root(self):
        self.select = cmds.ls(sl =1 , long=True )
        #print (self.select )q
        if self.select is None :
            return
        
        if len(self.select)>0:
            self.ui.define_path_le.setText(self.select[0])

    def check_option(self):
        
        for attr in self.task_attrs:
            for ax in self.axis:
                names  = "{}{}".format(attr , ax)
                widget = getattr(self.ui , "{}_cbx".format(names) )
                value = widget.isChecked()
                self.option[names] = value
        self.option["hasHistory"] = self.ui.isHistory_cbx.isChecked()
        self.option["same_name"] = self.ui.same_name_cbx.isChecked()
        #pprint.pprint(self.option)

    def get_childs(self):
        self.root_path = self.ui.define_path_le.text()
        self.items = []
        if not self.root_path or not cmds.objExists(self.root_path):
            return

        cmds.select(self.root_path , hi=1)
        child = cmds.ls(sl=1)
        cmds.select(cl=1)
        self.items = child or []
        #pprint.pprint(self.items)

    def organize_type_items(self , items , item_type = "transform"):
        if not isinstance(items , (list, tuple)):
            self.items = []
            return
        organize_list = []
        for item in items:
            if cmds.objectType(item) == item_type:
                organize_list.append(item)
        self.items = organize_list

    def organize_is_dag_items(self , items):
        organize_list = []

        for item in items:
            if self._is_dag(item):
                shp = cmds.listRelatives(item , s =1)
                if shp:
                    organize_list.append(item)

        self.items = organize_list



    def organize_option_attr_items(self , items , run = True):
        if not run:
            return

        tolerance = 1e-6
        organize_list = []
        checked_attrs = []

        for attr in self.task_attrs:
            for ax in self.axis:
                attr_name = "{}{}".format(attr, ax)
                if self.option.get(attr_name):
                    checked_attrs.append(
                        (attr_name, self.check_attr_value_task[attr])
                    )

        if not checked_attrs:
            return

        for item in items:
            for attr_name, default_value in checked_attrs:
                if not cmds.attributeQuery(attr_name, node=item, ex=True):
                    continue

                attr_value = cmds.getAttr("{}.{}".format(item, attr_name))
                if abs(attr_value - default_value) > tolerance:
                    organize_list.append(item)
                    break

        self.items = organize_list


    def organize_option_has_history(self , items , run = True):
        if not run:
            return

        organize_list = []
        for item in items:
            if self._hasHistory(item):
                organize_list.append(item)

        self.items = organize_list

    def organize_same_name_items(self , items , run = True):
        if not run:
            return

        organize_list = []
        for item in items:
            if "|" in item:
                organize_list.append(item)

        self.items = organize_list

    def upload_listWidget(self, items):
        self.ui.items_listWidget.clear()

        if len(items) > 0:
            uploads = [ item for item in items if cmds.objExists(item)]
            self.ui.items_listWidget.addItems(uploads)

    def select_in_listWidget_Items(self):
        items = self.ui.items_listWidget.selectedItems()
        names = [item.text() for item in items]
        selects = []
        for item in names:
            if cmds.objExists(item):
                selects.append(item)

        cmds.select(selects)

    def toggle_all_select(self):
        widget = self.ui.items_listWidget
        if len(widget.selectedItems()) == widget.count():
            widget.clearSelection()
        else:
            widget.selectAll()

    def save_prev_map(self):
        for key , widgetName , getAttr , setAttr , default in self._prevMap:
            widget = getattr(self.ui , widgetName)
            self._prevData[key] = getattr(widget , getAttr)()

        upData = {}
        if os.path.exists(prev_map_path):
            try:
                with io.open(prev_map_path , "r" , encoding= "utf-8") as f:
                    upData = json.load(f)
            except Exception as e:
                print (u">> 에러 : _prev.json 데이터 읽기 실패\n>> 초기화 후 덮어쓰기 실행 ")
        upData.update(self._prevData)

        try:
            with io.open(prev_map_path  , "w", encoding= "utf-8") as f:
                try:
                    json_str = json.dumps(upData, ensure_ascii=False, indent=4)
                    if isinstance(json_str, str):
                        json_str = json_str.decode('utf-8')
                    f.write(json_str)
                except:
                    json.dump(upData, f, ensure_ascii=False, indent=4)
            print (u">> _prev.json 가 저장되었습니다.")
        except Exception as e:
            print(u">> 에러 : _prev.json 저장 중 오류 발생: {}".format(e))

    def load_prev_map(self):
        data = None
        if os.path.exists(prev_map_path):
            try:
                with io.open(prev_map_path , "r" , encoding="utf-8") as f:
                    data = json.load(f)
            except:
                print(u">> 에러 : _prev.json 데이터 읽기 실패")
        if data:
            self._prevData.update(data)

            for key , widgetName , getAttr , setAttr , default in self._prevMap:
                widget = getattr(self.ui , widgetName)
                value = self._prevData.get(key , default)
                previous_signal_state = widget.blockSignals(True)
                try:
                    getattr(widget , setAttr)(value)
                finally:
                    widget.blockSignals(previous_signal_state)

    def closeEvent(self , event):
        try:
            self.save_prev_map()
        except Exception as e:
            print(u">> 종료 중 저장 실패: {}".format(e))


    def setup_icon(self):
        style = QApplication.style() 
        refresh_icon = style.standardIcon(QtWidgets.QStyle.SP_BrowserReload)
        iconMapTasks = [
            ( "refresh_define_btn" , refresh_icon),
            ( "refresh_listwidget_btn" , refresh_icon)
        ]

        for widget_name , icon in iconMapTasks:
            widget = getattr(self.ui , widget_name)
            getattr(widget , "setIcon")(icon)


    def init_ui(self , root_path ,ui_path ):
        is_ui = os.path.exists(ui_path)

        if not is_ui:
            raise ValueError(u">> {} 경로에 {}가 없습니다.".format(root_path , ui_path))

        f = QtCore.QFile(ui_path)
        f.open(QtCore.QFile.ReadOnly)
        loader = QtUiTools.QUiLoader()

        self.ui = loader.load(f, parentWidget=None)
        f.close()
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0) 
        main_layout.addWidget(self.ui)
        self.setWindowFlags(QtCore.Qt.Window)

    def _hasHistory(self , item):
        history = cmds.listHistory(item, pruneDagObjects=True) or []
        if not history:
            return False

        shapes = cmds.listRelatives(item, shapes=True, fullPath=True) or []

        excluded = cmds.ls([item] + shapes, long=True)
        history = cmds.ls(history, long=True)
        return any(node not in excluded for node in history)

    def _is_dag(self , node_name):
            """Maya 노드가 부모·자식 계층에 속할 수 있는 타입인지 확인한다.
    
            DAG는 Maya에서 transform, joint, shape처럼 계층을 이루는 노드를 뜻한다.
            화면에서 숨겨진 노드도 계층에 속할 수 있다. 이름이 존재하지 않으면
            경고를 출력한다.
    
            Args:
                node_name (str): 검사할 Maya 노드 이름.
    
            Returns:
                bool: 노드 타입에 ``dagNode``가 포함되어 있으면 True.
    
            Example:
                >>> is_joint_in_hierarchy = manager.is_dag('elbow_JNT')
            """
            if not cmds.objExists(node_name):
                print("Warning: '{}' 오브젝트가 존재하지 않습니다.".format(node_name))
                return False
                
            inherited_types = cmds.nodeType(node_name, inherited=True)
            
            return "dagNode" in inherited_types



    
#-------------------------------------------------------------------------





#-------------------------------------------------------------------------
def show():
    runUI = DesignerUI()
    runUI.show()


