from __future__ import annotations

import shutil
import zipfile
from copy import deepcopy
from pathlib import Path

from lxml import etree

NS = {
    "hp": "http://www.hancom.co.kr/hwpml/2011/paragraph",
    "hs": "http://www.hancom.co.kr/hwpml/2011/section",
}

INPUT = next(Path(".").glob("2026년 AI융합형 교육실 구축운영 계획서(등촌중).hwpx"))
OUTPUT = INPUT.with_name(INPUT.stem + "_작성완료_열림최종.hwpx")


def text_nodes(el):
    return el.findall(".//hp:t", NS)


def remove_line_layout(p) -> None:
    """Remove stale paragraph line layout data after text edits."""
    for lines in p.findall("hp:linesegarray", NS):
        p.remove(lines)


def edited_text_node(node) -> None:
    el = node
    while el is not None:
        if el.tag == f"{{{NS['hp']}}}p":
            remove_line_layout(el)
            return
        el = el.getparent()


def set_para_text(p, text: str, char_pr: str | None = "26") -> None:
    remove_line_layout(p)
    runs = p.findall("hp:run", NS)
    for run in runs:
        if char_pr is not None:
            run.set("charPrIDRef", char_pr)

    nodes = text_nodes(p)
    if not nodes:
        if not runs:
            run = etree.SubElement(p, f"{{{NS['hp']}}}run")
            run.set("charPrIDRef", char_pr or "26")
        else:
            run = runs[0]
        t = etree.SubElement(run, f"{{{NS['hp']}}}t")
        t.text = text
        return

    nodes[0].text = text
    for node in nodes[1:]:
        node.text = ""


def clear_para(p) -> None:
    remove_line_layout(p)
    for node in text_nodes(p):
        node.text = ""


def cell(tbl, row: int, col: int):
    for tc in tbl.findall("hp:tr/hp:tc", NS):
        addr = tc.find("hp:cellAddr", NS)
        if addr is not None and int(addr.get("rowAddr")) == row and int(addr.get("colAddr")) == col:
            return tc
    raise KeyError((tbl.get("id"), row, col))


def set_cell_text(tbl, row: int, col: int, text: str) -> None:
    tc = cell(tbl, row, col)
    ps = tc.findall(".//hp:subList/hp:p", NS)
    if not ps:
        return
    set_para_text(ps[0], text, char_pr=None)
    for p in ps[1:]:
        clear_para(p)


def set_cell_text_if_present(tbl, row: int, col: int, text: str) -> None:
    try:
        set_cell_text(tbl, row, col, text)
    except KeyError:
        return


def replace_exact(root, old: str, new: str) -> None:
    for node in root.findall(".//hp:t", NS):
        if node.text == old:
            node.text = new
            edited_text_node(node)


def replace_contains(root, old: str, new: str) -> None:
    for node in root.findall(".//hp:t", NS):
        if node.text and old in node.text:
            node.text = node.text.replace(old, new)
            edited_text_node(node)


def build_preview_text(root) -> str:
    lines = []
    for node in root.findall(".//hp:t", NS):
        if node.text and node.text.strip():
            lines.append(node.text.strip())
    return "\r\n".join(lines) + "\r\n"


def repack(original: Path, output: Path, section_xml: bytes, preview_text: str) -> None:
    def clone_info(info: zipfile.ZipInfo) -> zipfile.ZipInfo:
        cloned = zipfile.ZipInfo(info.filename, info.date_time)
        cloned.compress_type = info.compress_type
        cloned.comment = info.comment
        cloned.extra = info.extra
        cloned.internal_attr = info.internal_attr
        cloned.external_attr = info.external_attr
        cloned.create_system = info.create_system
        cloned.create_version = info.create_version
        cloned.extract_version = info.extract_version
        cloned.flag_bits = info.flag_bits
        cloned.volume = info.volume
        return cloned

    if output.exists():
        output.unlink()
    with zipfile.ZipFile(original, "r") as zin, zipfile.ZipFile(output, "w") as zout:
        names = zin.namelist()
        if "mimetype" in names:
            info = zin.getinfo("mimetype")
            zi = clone_info(info)
            zout.writestr(zi, zin.read("mimetype"))
        for name in names:
            if name == "mimetype":
                continue
            info = zin.getinfo(name)
            zi = clone_info(info)
            if name == "Contents/section0.xml":
                zout.writestr(zi, section_xml)
            elif name == "Preview/PrvText.txt":
                zout.writestr(zi, preview_text.encode("utf-8"))
            else:
                zout.writestr(zi, zin.read(name))


def main() -> None:
    with zipfile.ZipFile(INPUT, "r") as z:
        root = etree.fromstring(z.read("Contents/section0.xml"))

    replace_exact(root, "목  차(예시)", "목  차")
    replace_exact(root, "(예시)", "")

    sec = root.find(".//hs:sec", NS) or root
    paras = sec.findall("hp:p", NS)
    tbls = {tbl.get("id"): tbl for tbl in root.findall(".//hp:tbl", NS)}

    # Cover and application form.
    replace_exact(root, " ○○○", " 등촌중학교")
    t3 = tbls["2130414131"]
    set_cell_text(t3, 1, 2, "등촌중학교")
    set_cell_text(t3, 2, 2, "□공립 ■사립 □기타")
    set_cell_text(t3, 2, 6, "1981년")
    set_cell_text(t3, 3, 2, "중학교")
    set_cell_text(t3, 3, 6, "16학급")
    set_cell_text(t3, 4, 2, "406명")
    set_cell_text(t3, 4, 6, "31명")
    set_cell_text(t3, 5, 2, "■서울 □부산 □대구 □인천 □광주 □대전 □울산 □세종")
    set_cell_text(t3, 6, 2, "서울특별시 강서구 소재")
    set_cell_text(t3, 7, 2, "AI 융합형 교육실 1실(신청액 1억원), 지능형 과학실 1실, 정보실 2실")
    set_cell_text(t3, 8, 2, "강미선")
    set_cell_text(t3, 8, 5, "과학")
    set_cell_text(t3, 9, 2, "별도 기재")
    set_cell_text(t3, 9, 5, "별도 기재")
    set_cell_text(t3, 10, 2, "2026. 7.~9.")
    set_cell_text(t3, 10, 5, "100,000천원")
    participants = [
        ("강미선", "사업 총괄, 과학·데이터 탐구 수업안 개발", "과학", "별도 기재"),
        ("이강실", "공간 구축 협의, 스마트 그린 월 탐구 운영", "과학", "별도 기재"),
        ("정보 담당교사", "AI 모델링, 피지컬 컴퓨팅, 기자재 연수", "정보", "별도 기재"),
        ("국어·영어 담당교사", "보고서·영문 환경 신문·발표 지도", "국어·영어", "별도 기재"),
    ]
    for row, values in zip(range(12, 16), participants):
        set_cell_text(t3, row, 1, values[0])
        set_cell_text(t3, row, 2, values[1])
        set_cell_text(t3, row, 5, values[2])
        set_cell_text(t3, row, 7, values[3])

    # General status.
    t5 = tbls["2130414178"]
    set_cell_text(t5, 1, 1, "등촌중학교")
    set_cell_text(t5, 2, 4, "강미선")
    set_cell_text(t5, 2, 9, "교사")
    set_cell_text(t5, 2, 16, "과학")
    set_cell_text(t5, 3, 4, "별도 기재")
    set_cell_text(t5, 3, 15, "별도 기재")
    set_cell_text(t5, 4, 1, "□초등학교  ■중학교  □고등학교  □특수학교")
    set_cell_text(t5, 5, 1, "□공립 ■사립 □기타")
    set_cell_text(t5, 5, 11, "1981년")
    set_cell_text(t5, 6, 1, "■서울 □부산 □대구 □인천 □광주 □대전 □울산 □세종")
    set_cell_text(t5, 7, 1, "1학년 5학급 / 2학년 6학급 / 3학년 5학급")
    set_cell_text(t5, 7, 10, "31명")
    set_cell_text(t5, 7, 17, "406명")
    set_cell_text(t5, 8, 1, "1학년 5학급 / 2학년 6학급 / 3학년 5학급")
    set_cell_text(t5, 8, 10, "31명")
    set_cell_text(t5, 8, 17, "406명")
    set_cell_text(t5, 9, 3, "■ 2025년 STEAM 클럽운영 / ■ 융합탐구 프로젝트 운영")
    set_cell_text(t5, 9, 12, "■ [유형1] AI·정보교육 선도형")
    set_cell_text(t5, 10, 3, "■ 참여     □ 미참여")
    set_cell_text(t5, 10, 12, "□ 운영중    ■ 미운영")
    set_cell_text(t5, 11, 10, "■")
    set_cell_text(t5, 11, 17, "□")
    set_cell_text(t5, 12, 7, "2026년 9월 완료")
    set_cell_text(t5, 13, 2, "122.82㎡")
    set_cell_text(t5, 13, 10, "교실 2개")
    set_cell_text(t5, 13, 17, "방과후교실")
    set_cell_text(t5, 14, 2, "과학, 정보, 국어, 영어, 사회 및 창의적 체험활동")
    set_cell_text(t5, 15, 2, "다목적관 2층 다목적실, 인접 정보실 2개와 연계 가능")

    t6 = tbls["2130414179"]
    projects = [
        ("구 음악실 공간 구획", "8,500", "2025", "학교 자체", "유휴공간 재구조화"),
        ("지능형 과학실 구축", "50,000", "2024", "서울시교육청", "전자칠판·협업형 탐구환경 조성"),
        ("별관동 개선", "995,279", "2024", "서울시교육청", "문화예술 소극장 등 별관 개선"),
        ("영어교실 개선", "17,990", "2024", "학교 자체", "영어 수업 공간 개선"),
    ]
    for row, values in zip(range(1, 5), projects):
        for col, val in enumerate(values, start=1):
            set_cell_text(t6, row, col, val)

    # Section I.
    ptexts = {
        30: "□ 등촌중학교는 전교생 406명이 정규수업과 창체에서 활용하는 AI·데이터 융합교육 공간 구축 추진",
        31: "ㅇ AI교육 선도학교·AI 중점학교 사례의 교육과정 편성, 동아리, 교원 연수, 학부모 안내 구조 반영",
        32: "- 현재 관찰·측정·AI 도움·친구 검토·발표 활동이 여러 교실로 분산되어 중학생 프로젝트 운영에 제약",
        33: "- 별관 2층 다목적실 122.82㎡를 등촌 하이랩으로 조성하고 Active Lab, 데이터 사이언스, 스마트 그린 월 반영",
        34: "- 1학년 정보, 2학년 과학·정보, 3학년 과학·국어·영어, 동아리·창체를 학년 연계형 D-STEAM으로 운영",
        37: "□ 시설 개선보다 교육과정 전환을 위한 공간 구축 필요",
        38: "ㅇ 중학생이 생활 문제를 관찰하고 직접 측정한 뒤 AI 도움을 받아 검토·표현하는 수업 환경 필요",
        39: "- 2024년 지능형 과학실, 별관동 개선, 영어교실 개선 경험을 바탕으로 공사·검수·수업 적용 절차 확보",
        40: "- 기대성과: 전 학년 16학급 활용, 공동 수업안 6종, 루브릭 2종, 학생 포트폴리오, 공개수업 체계 구축",
        41: "- 데이터 리터러시, 근거 기반 표현, 협업, 문제 해결력, AI 윤리 의식, 생태 감수성 함양 목표",
        44: "□ 교장 총괄, 교감 조정, 교육과정부·과학정보부 공동 운영 체계로 추진",
        45: "ㅇ 등촌 AI-Eco 융합 추진 TF 구성으로 공간 구축, 수업 개발, 기자재 관리, 성과 공유 분담",
        46: "- 행정실은 계약·검수·정산, 참여 교원은 교과별 D-STEAM 수업안·활동지·평가 루브릭 개발",
        47: "- 학생 자문단과 학부모 의견 수렴을 통해 사용 규칙, AI 윤리 안내, 산출물 공개 범위 보완",
        48: "- 월 1회 협의회에서 공정률, 예산, 안전, 수업 준비, 기자재 상태, LMS 산출물 관리 점검",
    }
    for idx, text in ptexts.items():
        set_para_text(paras[idx - 1], text)

    # Status tables.
    t8 = tbls["2130414158"]
    status_vals = {
        (0, 1): "자료 없음", (0, 3): "자료 없음",
        (1, 1): "자료 없음", (1, 3): "2실",
        (2, 1): "자료 없음", (2, 3): "자료 없음",
        (3, 1): "자료 없음", (3, 3): "1실",
    }
    for (r, c), v in status_vals.items():
        set_cell_text(t8, r, c, v)

    t9 = tbls["2130414159"]
    for row, values in zip(range(1, 4), [
        ("SEN스쿨 선도학교", "서울시교육청", "2025~", "자료 없음", "SenGPT 등 서울교수학습플랫폼 활용"),
        ("AI 중점학교 운영 준비", "서울시교육청", "2026~", "자료 없음", "AI·정보교육 선도형 운영 기반 마련"),
        ("D-STEAM 융합 수업", "학교 자체", "연중", "자료 없음", "과학·정보·국어·영어 융합 프로젝트 운영"),
    ]):
        for col, val in enumerate(values, start=1):
            set_cell_text(t9, row, col, val)

    t10 = tbls["2130414160"]
    for row, values in zip(range(1, 4), [
        ("지능형 과학실 구축", "서울시교육청", "2024", "50,000천원", "전자칠판·협업형 탐구환경 구축"),
        ("별관동 개선", "서울시교육청", "2024", "995,279천원", "문화예술 소극장 등 공간 개선"),
        ("영어교실 개선", "학교 자체", "2024", "17,990천원", "융합 수업 활용 공간 개선"),
    ]):
        for col, val in enumerate(values, start=1):
            set_cell_text(t10, row, col, val)

    t11 = tbls["2130414161"]
    for row, values in zip(range(1, 3), [
        ("AI 융합형 교육실 구축", "서울시교육청", "2026", "100,000천원", "다목적실 AI 융합 공간 조성"),
        ("차년도 D-STEAM 고도화", "학교 자체", "2027", "추후 편성", "수업 모델 보완 및 교내 확산"),
    ]):
        for col, val in enumerate(values, start=1):
            set_cell_text(t11, row, col, val)

    for idx, text in {
        67: "ㅇ 강서구 생활환경, 학교 생태전환교육, 잔반 ZERO 데이터를 실제 탐구 문제로 연결 가능",
        68: "- 대상 공간은 다목적관 2층 122.82㎡이며 인접 정보실 2개와 연계해 분석·제작·발표 분산 운영 가능",
        69: "- Active Lab, 데이터 사이언스 워크스테이션, 스마트 그린 월, 글로벌 협력 공간, 학생 쇼케이스 존 구성",
        72: "ㅇ 중학생은 어려운 원리보다 생활 문제를 직접 측정하고 AI로 검토할 때 데이터와 윤리를 함께 이해",
        73: "- 교원은 지능형 과학실, SEN스쿨, 에듀테크 실증, AI 융합교육 대학원 경험을 수업 개발에 반영",
        74: "- 1학년 관찰·표현, 2학년 센서 분석, 3학년 영문 기사·보고서 제작으로 단계형 활동 적용",
        77: "ㅇ 현재 정보, 과학 탐구, 자유학기제, 창체에서 AI·디지털 기반 수업 확대 중",
        78: "- 구축 후 스마트 그린 월 생태 데이터, 글로벌 에코 데이터 사이언스, Eat Clean 잔반 ZERO 운영",
        79: "- 16학급 전체 활용, LMS 산출물 누적, 공동 수업안 6종과 루브릭 2종 개발로 교육과정화",
    }.items():
        set_para_text(paras[idx - 1], text)

    # Section II.
    t13 = tbls["2130414164"]
    set_cell_text(t13, 1, 0, "다목적실")
    set_cell_text(t13, 1, 1, "방과후교실 및 다목적 활동")
    set_cell_text(t13, 1, 2, "1실")
    set_cell_text(t13, 1, 3, "122.82㎡")

    t14 = tbls["2130414165"]
    for r, c, txt in [
        (0, 0, "다목적실 정면 사진"),
        (0, 1, "다목적실 우측 사진"),
        (2, 0, "다목적실 좌측 사진"),
        (2, 1, "공간 배치도"),
    ]:
        set_cell_text(t14, r, c, txt)

    t15 = tbls["2130414166"]
    set_cell_text(t15, 0, 0, "기존 다목적실")
    set_cell_text(t15, 0, 2, "등촌 하이랩")
    set_cell_text(t15, 1, 0, "방과후교실 중심 활용과 일부 일방향 배치로 전원, 네트워크, 보관, 산출물 공유 체계가 부족함")
    set_cell_text(t15, 1, 2, "Active Lab, 데이터 사이언스, 스마트 그린 월, 글로벌 협력·쇼케이스 기능을 갖춘 가변형 협업 교실")

    for idx, text in {
        91: "□ 공간 구축 목표: 데이터로 질문하고 AI로 분석하며 협업으로 해결하는 등촌 하이랩 조성",
        92: "ㅇ Active Lab, 데이터 사이언스, 스마트 그린 월, 글로벌 협력, 쇼케이스, 보관·관리 기능 구성",
        93: "- 1억 원 기본형 예산 안에서 전기·통신, 무선망, 충전·보관, 안전 동선, 전시 구조 우선 구축",
        96: "- 7~8월 집중 공사, 9월 개관·시범수업, 10월부터 16학급 대상 중학생 친화 프로젝트 운영",
        97: "□ 기타 운영 계획",
        98: "ㅇ 교사 대상 기자재 실습 연수, AI 활용 검증 절차 연수, 9월 시범수업 후 수업안 보완",
        99: "- 기자재 대여 기록, 안전 점검표, AI 사전교육 여부, 학생 산출물을 LMS와 운영 대장으로 관리",
        100: "- 강서양천 K-STEM Bank 등 외부 교구 대여 체계와 연계하여 교구 활용 범위 확대",
    }.items():
        set_para_text(paras[idx - 1], text)

    t16 = tbls["2130414167"]
    equipment_rows = [
        ("보유", "1", "정보실 컴퓨터", "35", "정보 수업 및 기초 데이터 처리", "기존"),
        ("보유", "2", "지능형 과학실 전자칠판", "1", "탐구 결과 공유 및 발표", "2024"),
        ("구입", "1", "학생용 노트북", "10", "AI·데이터 분석 및 산출물 제작", "2026"),
        ("구입", "2", "스마트 센서·그린 월·AI 로봇 세트", "1식", "환경 데이터 수집·분석·피지컬 컴퓨팅", "2026"),
    ]
    for row, values in zip(range(1, 5), equipment_rows):
        for col, val in enumerate(values):
            set_cell_text(t16, row, col, val)

    # Section III.
    for idx, text in {
        108: "□ D-STEAM 교육과정 개발",
        109: "ㅇ 정보의 AI 기초, 과학의 관찰·측정, 국어·영어의 보고서·매체 제작을 한 흐름으로 연결",
        110: "- 관찰, 측정, 질문, AI 도움, 친구 검토, 발표·전시 6단계로 중학생이 따라가기 쉬운 수업 운영",
        111: "- 공동 수업안 6종, 활동지, 루브릭 2종, AI 안전 사용 약속, 개인정보·저작권 체크리스트 개발",
        120: "□ 주요 개발 과목: 과학, 정보, 국어, 영어, 사회, 창의적 체험활동",
        121: "ㅇ 과학은 센서 측정과 스마트 그린 월 관찰, 정보는 쉬운 AI·피지컬 컴퓨팅 활동 담당",
        122: "- 국어·영어는 탐구 보고서와 영어 환경 신문 제작, 사회는 학교 주변 문제 제안 활동으로 연계",
        123: "- 구축 공간을 모둠 활동, 데이터 정리, 친구 검토, 짧은 발표, 학생 산출물 전시 공간으로 활용",
        127: "□ 정규수업과 창체를 연계한 운영",
        128: "ㅇ 1학년 정보 93명, 2학년 과학·정보 179명, 3학년 과학·국어·영어 134명 대상 운영",
        129: "- 자율동아리는 Eat Clean 잔반 ZERO 데이터 수집, 자동 측정 시스템, 자율주행 수거 로봇 제작",
        130: "- 전 학년 창체에서 AI 윤리, 데이터 신뢰성, 개인정보 보호, 저작권, 산출물 공유 활동 실시",
    }.items():
        set_para_text(paras[idx - 1], text)

    t18 = tbls["2130414169"]
    set_cell_text(t18, 0, 1, "과학·정보·국어·영어·사회·창체")
    set_cell_text(t18, 1, 1, "기후 변화와 환경 / 인공지능과 데이터 / 매체와 설득 / 환경과 삶 / AI 윤리")
    set_cell_text(t18, 2, 1, "관찰·측정, 센서 데이터, AI 도움, 친구 검토, 영문 환경 신문, 지역 문제 제안")
    set_cell_text(t18, 3, 1, "데이터 기록, 쉬운 그래프, AI 도움받기, 탐구 보고서, 영문 기사, 결과 검토")
    set_cell_text(t18, 4, 1, "Active Lab, 데이터 사이언스 워크스테이션, 스마트 그린 월, 글로벌 협력 공간, 쇼케이스 존 활용")

    t19 = tbls["2130414170"]
    set_cell_text(t19, 0, 1, "정보 / 과학·정보 / 과학·국어·영어 / 국어·사회 / 자율동아리")
    set_cell_text(t19, 1, 1, "1~3학년")
    set_cell_text(t19, 2, 1, "전교생 406명 중 교과·창체 계획에 따라 순차 운영")
    set_cell_text(t19, 3, 1, "2026년 9월~2027년 2월")
    set_cell_text(t19, 4, 1, "AI 기초, 학교 환경 측정, 그린 월 관찰, Eat Clean 잔반 ZERO, AI 안전 사용")
    set_cell_text(t19, 5, 1, "학생용 노트북, 환경 센서, AI 로봇 키트, 전자칠판, SenGPT, LMS, 운영 체크리스트")

    # Sections IV-VI.
    for idx, text in {
        136: "□ 학교장 총괄과 교육과정부·과학정보부 공동 운영 체계로 추진",
        137: "ㅇ 4월 TF 구성, 5월 실측·설계 협의, 6월 계약·발주, 7~8월 공사, 9월 시범수업 일정 확정",
        138: "- 학기별 활용 계획, 예약 관리, 기자재 점검, AI 안전 사용 안내, 수업 나눔, 만족도 조사 정례화",
        139: "- 2024년 지능형 과학실 구축 경험을 바탕으로 공사·기자재·수업 적용 절차 안정 운영",
        142: "□ 참여 교원은 AI·디지털 기반 수업 도구와 융합 수업 운영 경험 보유",
        143: "ㅇ AI 융합교육 대학원, 에듀테크 실증교사단, SEN스쿨 운영 경험을 쉬운 수업안 개발에 반영",
        144: "- 5~8월 공간 활용, 센서·로봇, 데이터 정리, 생성형 AI 안전 사용 연수 후 9월 시범수업 적용",
        145: "- 11~12월 수업 나눔, 평가 루브릭, AI 윤리 체크리스트 보완 후 2027학년도 교육과정 반영",
        148: "□ 과학, 정보, 국어, 영어, 사회 교과가 역할을 분담하여 운영",
        149: "ㅇ 과학은 관찰·측정, 정보는 AI·피지컬 컴퓨팅, 국어·영어는 산출물 제작과 발표 담당",
        150: "- 교육과정부는 시간표와 교육과정 편성, 행정실은 예산·계약·안전 점검을 지원",
        151: "- 교과별 활동 결과를 LMS에 누적하여 공동 수업 자료와 학생 포트폴리오로 관리",
        155: "□ 교육과정부와 과학정보부 공동 주관으로 운영 조직 구성",
        156: "ㅇ 공간 관리, 기자재 관리, 수업 운영, 성과 관리 담당자를 지정",
        157: "- 월 1회 운영 협의회에서 예약 현황, 기자재 상태, 수업 결과, 안전 점검 사항 확인",
        158: "- 학생 자문단을 운영하여 사용 규칙, 쉬는 시간 관리, 전시, 산출물 공개 범위 함께 점검",
        162: "□ 컴시간 알리미와 학교 LMS를 연계한 예약·운영 체계 구축",
        163: "ㅇ 교사는 수업 목적, 사용 기자재, 학생 수, 안전 유의사항, AI 활용 여부를 입력하고 담당 부서 승인",
        164: "- 수업 일시, 담당 교사, 사용 기자재, 학생 산출물, 안전 점검, 개인정보·저작권 결과 기록",
        165: "- 기자재에는 대여 번호를 부여하고 충전함·보관함에 분류하여 관리",
        169: "□ 교육과정 안에서 지속적으로 활용되는 수업 공간으로 운영",
        170: "ㅇ 정보, 과학, 국어, 영어 교과의 연간 운영 계획에 등촌 하이랩 활용 단원 반영",
        171: "- 2026학년도 2학기 16학급 전체 활용, 60차시 이상 운영, 월 1회 기자재 점검 실시",
        172: "- 강서양천 K-STEM Bank 등 외부 교구 대여 체계와 연계하여 교구 활용 범위 확대",
        175: "□ 성과 공유는 교내와 교외로 나누어 추진",
        176: "ㅇ 교내 수업 나눔의 날, 학생 산출물 전시, 학부모 공개수업 운영",
        177: "- 강서양천교육지원청, 인근 초등학교·특수학교, 지역사회와 수업 사례와 학생 산출물 공유",
        178: "- 2027년 1~2월 D-STEAM 수업 사례집 제작, 차년도 교육과정 반영",
    }.items():
        set_para_text(paras[idx - 1], text)

    # Schedule.
    t24 = tbls["2141764184"]
    schedule_rows = [
        ("신청·설계·계약", ["●", "●", "●", "", "", "", "", "", "", "", ""], "TF 구성, 실측, 설계 확정"),
        ("공간 공사·기자재 세팅", ["", "", "", "●", "●", "", "", "", "", "", ""], "여름방학 집중 공사"),
        ("개관·시범수업·본운영", ["", "", "", "", "", "●", "●", "", "", "", ""], "9월 개관, 10월 본운영"),
        ("성과 공유·정산·차년도 계획", ["", "", "", "", "", "", "", "●", "●", "●", "●"], "사례집 및 정산"),
    ]
    for r, (label, marks, note) in zip(range(2, 6), schedule_rows):
        set_cell_text(t24, r, 0, label)
        for i, mark in enumerate(marks, start=1):
            set_cell_text(t24, r, i, mark)
        set_cell_text(t24, r, 12, note)
    for col, pct in enumerate(["10", "20", "30", "50", "70", "80", "90", "95", "98", "100", "100"], start=1):
        set_cell_text(t24, 6, col, pct)

    # Budget.
    t26 = tbls["2131399842"]
    budget = {
        1: ("공간구축비", "다목적실 122.82㎡ 바닥·인테리어, 전기·통신망, 무선망 공사", "80,000", "80.0%"),
        2: ("기기·교구", "학생용 노트북, 대형 전자칠판, 환경 센서, AI 로봇 세트", "6,000", "10.0%"),
        3: ("학습용 가구", "이동식 책상·의자, 충전·보관함, 발표·전시 가구", "4,000", "4.0%"),
        4: ("출장비", "선정교 사례 조사 및 성과 공유회 참석", "500", "0.5%"),
        5: ("인쇄비", "활동지, 운영 매뉴얼, 성과 공유 자료 인쇄", "500", "0.5%"),
        6: ("전문가활용비", "AI 융합 수업 컨설팅 및 교원 연수", "2,000", "2.0%"),
        7: ("문헌구입비", "AI·데이터·생태전환 융합교육 자료", "500", "0.5%"),
        8: ("사무용품비", "프로젝트 운영 소모품 및 전시 물품", "500", "0.5%"),
        9: ("프로그램 개발비", "D-STEAM 자료, 평가 루브릭, 학생 워크북 개발", "5,000", "5.0%"),
        10: ("업무추진비", "구축·운영 협의회 및 교원학습공동체 협의", "1,000", "1.0%"),
        11: ("합계", "", "100,000", "100.0%"),
    }
    for row, values in budget.items():
        if row == 11:
            set_cell_text(t26, row, 2, "합계")
            set_cell_text(t26, row, 3, "")
            set_cell_text(t26, row, 4, values[2])
            set_cell_text(t26, row, 5, values[3])
        else:
            set_cell_text(t26, row, 2, values[0])
            set_cell_text(t26, row, 3, values[1])
            set_cell_text(t26, row, 4, values[2])
            set_cell_text_if_present(t26, row, 5, values[3])

    # Clear remaining obvious instruction-only blue notes that were not replaced.
    for p in paras:
        joined = "".join(n.text or "" for n in text_nodes(p))
        if joined.strip().startswith("※") and "시도교육청" not in joined and "줄 추가" not in joined:
            # Keep already replaced content; remove leftover original instructions only.
            if "기재" in joined or "작성" in joined or "예시" in joined:
                clear_para(p)

    section_xml = etree.tostring(
        root,
        encoding="UTF-8",
        xml_declaration=True,
        pretty_print=False,
    )
    repack(INPUT, OUTPUT, section_xml, build_preview_text(root))
    print(OUTPUT.name)


if __name__ == "__main__":
    main()
