CE_PREFIX ?= $(CURDIR)/build/wine-evc3
CE_WINE = WINEPREFIX="$(abspath $(CE_PREFIX))" WINEDEBUG=-all wine
BUILD_ROOT ?= /srv/debug/pWiki
CE_TARGET ?= sh3
CE_INCLUDE = C:\evc3\cd2\HPC30SDK\INCLUDE

ifeq ($(CE_TARGET),sh3)
OUT = $(BUILD_ROOT)/ce
CE_BIN = C:\evc3\cd1\WCE\WCE200\BIN
CE_MACHINE = SH3
CE_COMPILER = SHCL.EXE
CE_SUBSYSTEM = 2.00
CE_DEFINES = /DSHx /DSH3 /D_SH3_ /DUNDER_CE=200 /D_WIN32_WCE=200
CE_IMPORTS = $(OUT)/coredll.lib
else
OUT = $(BUILD_ROOT)/$(CE_TARGET)
CE_BIN = C:\evc3\WCE\WCE300\BIN
CE_MACHINE = ARM
CE_COMPILER = CLARM.EXE
CE_DEFINES = /DARM /D_ARM_ /QRarch4
# The Handheld PC SDK here has no ARM libraries.
CE_SDK = C:\evc3\POCKTSDK\PROGRAM FILES
CE_LIB = $(CE_SDK)\LIB\ARM
CE_LIBS = "$(CE_LIB)\COREDLL.LIB" "$(CE_LIB)\CORELIBC.LIB"
ifeq ($(CE_TARGET),hpcarm)
CE_SUBSYSTEM = 2.11
CE_DEFINES += /DUNDER_CE=211 /D_WIN32_WCE=211
else ifeq ($(CE_TARGET),mobile)
CE_INCLUDE = $(CE_SDK)\INCLUDE
CE_SUBSYSTEM = 4.20
CE_DEFINES += /DUNDER_CE=300 /D_WIN32_WCE=300 /DWIN32_PLATFORM_PSPC=300 /DPWIKI_WINDOWS_MOBILE
CE_LIBS += "$(CE_LIB)\AYGSHELL.LIB"
else
$(error CE_TARGET must be sh3, hpcarm or mobile)
endif
endif

CE_COMPILE = $(CE_WINE) "$(CE_BIN)\$(CE_COMPILER)" /nologo /c /W3 /O2 /DUNICODE /D_UNICODE $(CE_DEFINES)
win = $(subst /,\,$(if $(filter /%,$(1)),Z:$(1),$(1)))

.DELETE_ON_ERROR:
.PHONY: all check-ce sample
all: $(OUT)/pWiki.exe

check-ce: $(OUT)/pWiki.exe
	python3 tools/check_ce.py --target $(CE_TARGET) "$<"

sample: $(OUT)/sample.pwk

$(OUT):
	mkdir -p $@

$(OUT)/pwiki.obj: ce/pwiki.c core/archive.h Makefile | $(OUT)
	$(CE_COMPILE) \
		/I"$(CE_INCLUDE)" /Fo"$(call win,$@)" "$(call win,$<)"

$(OUT)/coredll.lib: ce/coredll.def Makefile | $(OUT)
	$(CE_WINE) "$(CE_BIN)\LIB.EXE" /nologo /machine:SH3 /def:"$(call win,$<)" /out:"$(call win,$@)"

$(OUT)/archive.obj: core/archive.c core/archive.h Makefile | $(OUT)
	$(CE_COMPILE) \
		/I"$(CE_INCLUDE)" /Fo"$(call win,$@)" "$(call win,$<)"

$(OUT)/pWiki-icon.res: ce/icons/pWiki-16.png ce/icons/pWiki-32.png ce/icon_resource.py | $(OUT)
	python3 ce/icon_resource.py $< ce/icons/pWiki-32.png $@

$(OUT)/pWiki-icon.obj: $(OUT)/pWiki-icon.res
	$(CE_WINE) "$(CE_BIN)\CVTRES.EXE" /nologo /machine:$(CE_MACHINE) /windowsce /out:"$(call win,$@)" "$(call win,$<)"

$(OUT)/pWiki.exe: $(OUT)/pwiki.obj $(OUT)/archive.obj $(OUT)/pWiki-icon.obj $(CE_IMPORTS)
	$(CE_WINE) "$(CE_BIN)\LINK.EXE" /nologo /subsystem:windowsce,$(CE_SUBSYSTEM) /machine:$(CE_MACHINE) \
		/entry:WinMain /nodefaultlib /out:"$(call win,$@)" $(foreach file,$^,"$(call win,$(file))") $(CE_LIBS)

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
