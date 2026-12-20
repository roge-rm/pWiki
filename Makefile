CE_PREFIX ?= $(CURDIR)/build/wine-evc3
CE_WINE = WINEPREFIX="$(abspath $(CE_PREFIX))" WINEDEBUG=-all wine
CE_BIN = C:\evc3\cd1\WCE\WCE200\BIN
CE_INCLUDE = C:\evc3\cd2\HPC30SDK\INCLUDE
CE_DEFINES = /DSHx /DSH3 /D_SH3_ /DUNDER_CE=200 /D_WIN32_WCE=200 /DUNICODE /D_UNICODE
BUILD_ROOT ?= /srv/debug/pWiki
OUT = $(BUILD_ROOT)/ce
win = $(subst /,\,$(if $(filter /%,$(1)),Z:$(1),$(1)))

.DELETE_ON_ERROR:
.PHONY: all check-ce sample
all: $(OUT)/pWiki.exe

check-ce: $(OUT)/pWiki.exe
	python3 tools/check_ce.py "$<"

sample: $(OUT)/sample.pwk

$(OUT):
	mkdir -p $@

$(OUT)/pwiki.obj: ce/pwiki.c core/archive.h Makefile | $(OUT)
	$(CE_WINE) "$(CE_BIN)\SHCL.EXE" /nologo /c /W3 /O2 $(CE_DEFINES) \
		/I"$(CE_INCLUDE)" /Fo"$(call win,$@)" "$(call win,$<)"

$(OUT)/coredll.lib: ce/coredll.def Makefile | $(OUT)
	$(CE_WINE) "$(CE_BIN)\LIB.EXE" /nologo /machine:SH3 /def:"$(call win,$<)" /out:"$(call win,$@)"

$(OUT)/archive.obj: core/archive.c core/archive.h Makefile | $(OUT)
	$(CE_WINE) "$(CE_BIN)\SHCL.EXE" /nologo /c /W3 /O2 $(CE_DEFINES) \
		/I"$(CE_INCLUDE)" /Fo"$(call win,$@)" "$(call win,$<)"

$(OUT)/pWiki-icon.res: ce/icons/pWiki-16.png ce/icons/pWiki-32.png ce/icon_resource.py | $(OUT)
	python3 ce/icon_resource.py $< ce/icons/pWiki-32.png $@

$(OUT)/pWiki-icon.obj: $(OUT)/pWiki-icon.res
	$(CE_WINE) "$(CE_BIN)\CVTRES.EXE" /nologo /machine:SH3 /windowsce /out:"$(call win,$@)" "$(call win,$<)"

$(OUT)/pWiki.exe: $(OUT)/pwiki.obj $(OUT)/archive.obj $(OUT)/pWiki-icon.obj $(OUT)/coredll.lib
	$(CE_WINE) "$(CE_BIN)\LINK.EXE" /nologo /subsystem:windowsce,2.00 /machine:SH3 \
		/entry:WinMain /nodefaultlib /out:"$(call win,$@)" $(foreach file,$^,"$(call win,$(file))")

$(OUT)/sample.pwk: tools/sample.py tools/pack.py | $(OUT)
	python3 -B $< $@

PALMSDK ?= $(CURDIR)/build/palm-os-sdk
PALMOS ?= $(PALMSDK)/sdk-4/include
PALM_CC ?= m68k-palmos-gcc
PILRC ?= pilrc
BUILD_PRC ?= build-prc
PALM_OUT = $(BUILD_ROOT)/palm
PALM_RES = $(PALM_OUT)/resources
PALM_INCLUDES = -Icore -I$(PALMOS) -I$(PALMOS)/Core -I$(PALMOS)/Core/System \
	-I$(PALMOS)/Core/UI -I$(PALMOS)/Core/Hardware -I$(PALMOS)/Libraries \
	-I$(PALMOS)/Libraries/PalmOSGlue -I$(PALMOS)/Dynamic -I$(PALMOS)/Extensions \
	-I$(PALMOS)/Extensions/ExpansionMgr

.PHONY: palm
palm: $(PALM_OUT)/pWiki.prc

$(PALM_OUT) $(PALM_RES):
	mkdir -p $@

$(PALM_OUT)/pWiki: palm/pwiki.c palm/resources.h core/archive.c core/archive.h Makefile | $(PALM_OUT)
	$(PALM_CC) -O2 -Wall -Wno-unknown-pragmas $(PALM_INCLUDES) \
		palm/pwiki.c core/archive.c -o $@

$(PALM_RES)/stamp: palm/pWiki.rcp palm/resources.h palm/icons.py ce/icons/pWiki-32.png | $(PALM_RES)
	python3 -B palm/icons.py "$(@D)"
	$(PILRC) -q -I palm -I "$(@D)" palm/pWiki.rcp "$(@D)"
	touch $@

$(PALM_OUT)/pWiki.prc: $(PALM_OUT)/pWiki $(PALM_RES)/stamp palm/pWiki.def
	$(BUILD_PRC) -o $@ palm/pWiki.def $(PALM_OUT)/pWiki $(PALM_RES)/*.bin
