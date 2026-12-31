from prd_tools import Part

p = Part("05", guard="Python ≥3.12")
p.subrow("| 平台 | Windows 10+ / macOS 13+ / Linux 主流发行版；Python ≥3.11 | Windows 一等（G4） |",
         "| 平台 | Windows 10+ / macOS 13+ / Linux 主流发行版；Python ≥3.12（Q-02 已确认） | Windows 一等（G4） |")
p.save()
