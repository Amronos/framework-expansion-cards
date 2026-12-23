import sys
from OCP.IFSelect import IFSelect_RetDone
from OCP.Message import Message_ProgressRange
from OCP.RWGltf import RWGltf_CafWriter
from OCP.RWMesh import RWMesh_NameFormat
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TCollection import TCollection_AsciiString, TCollection_ExtendedString
from OCP.OCP.collections import IndexedDataMap_TCollection_AsciiString_TCollection_AsciiString as FileInfo
from OCP.OCP.collections import Sequence_TDF_Label
from OCP.TDocStd import TDocStd_Document
from OCP.XCAFDoc import XCAFDoc_DocumentTool
from OCP.BRepMesh import BRepMesh_IncrementalMesh

source, target, chord = sys.argv[1], sys.argv[2], float(sys.argv[3])
doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
reader = STEPCAFControl_Reader()
reader.SetNameMode(True)
reader.SetColorMode(True)
assert reader.ReadFile(source) == IFSelect_RetDone
assert reader.Transfer(doc)
shapes = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
roots = Sequence_TDF_Label()
shapes.GetFreeShapes(roots)
for i in range(1, roots.Length() + 1):
    BRepMesh_IncrementalMesh(shapes.GetShape_s(roots.Value(i)), chord, False, 0.2, True)
writer = RWGltf_CafWriter(TCollection_AsciiString(target), True)
writer.SetNodeNameFormat(RWMesh_NameFormat.RWMesh_NameFormat_ProductOrInstance)
writer.SetMeshNameFormat(RWMesh_NameFormat.RWMesh_NameFormat_Product)
print("written", writer.Perform(doc, FileInfo(), Message_ProgressRange()))
