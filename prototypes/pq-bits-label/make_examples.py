# SPDX-FileCopyrightText: 2026 Mohamed Al-Qahiri and contributors
# SPDX-License-Identifier: Apache-2.0

"""Build explicitly synthetic examples and a bounded literature-extraction card."""
import copy
from pathlib import Path
import pqlabel as pq

ROOT = Path(__file__).resolve().parent
DATE = "2026-11-26"


def claim(key, name, value=None, unit=None, status="unknown", refs=None, reason="لم يحدد أو يقس في هذا المثال", uncertainty=None):
    return dict(id=key, name=name, value=value, unit=unit, status=status,
                evidence_refs=refs or [], unknown_reason=reason if value is None else None,
                uncertainty=uncertainty)


def base(subject_id, title, kind):
    return {
        "schema_version": pq.VERSION,
        "identity": dict(record_id=subject_id + ":record-v1", subject_id=subject_id,
                         revision=1, supersedes=None, predecessor_digest=None,
                         issued_on=DATE, title=title, record_kind=kind),
        "provenance": {
            "design_sources": [],
            "contributors": [
                {"agent": "محمد القاهري", "role": "صاحب إطار PQ-Bits وفرضية الليبل المرتبط بمعلومات المعالجة؛ لا ينسب إليه تنفيذ هذه الشيفرة"},
                {"agent": "ChatGPT / Codex", "role": "صياغة هذا الامتداد وتنفيذ النموذج والاختبارات وإعداد أمثلة العرض؛ يحتاج مراجعة بشرية", "model_version": None}
            ],
            "attribution_estimates": [
                dict(dimension=d, fraction=None, denominator=denominator,
                     method="تصريح وأدلة ومراجعة لاحقة؛ لا يوجد تقدير معاير الآن",
                     overlap_possible=True, evidence_refs=[], uncertainty=None,
                     unknown_reason="لم يجر تقدير أو اعتماد هذه النسبة")
                for d, denominator in [
                    ("design_inheritance", "مجموع إسهام التصميم في النسخة المحددة، بعد تعريف حدودها"),
                    ("design_addition", "مجموع إسهام التصميم في النسخة المحددة، بعد تعريف حدودها"),
                    ("effort", "إجمالي الجهد ضمن مهمة وفترة ووحدة جهد محددة لاحقًا"),
                    ("automated_role", "إجمالي دور الإنتاج الآلي في مخرج محدد وبمنهج يحدد لاحقًا")]
            ],
            "transformation_dimensions": {"pre_transform_inheritance": None,
                "retained_post_transform_inheritance": None, "degradation_loss": None,
                "enhancement_synergy_gain": None, "note": "حقول بحثية غير معايرة، قد تتداخل ولا تجمع آليًا"},
            "acod": {"N": None, "U": None, "E": None, "R": None, "H": None,
                     "confidence": "C0", "design_gate": "needs_review", "abundance_gate": "needs_review"},
            "realized_benefit": {"value": None, "status": "unknown", "note": "سجل مستقل عن الأصل التاريخي؛ لا استحقاق مالي آلي"}
        },
        "processing": {
            "event_id": None, "protocol_id": None, "protocol_version": None,
            "conditions": [], "accounting": None,
            "metrics": [claim("processing-energy", "طاقة المعالجة لكل كغ منتج صالح", unit="kWh/kg"),
                        claim("collection-to-product", "المردود من الجمع إلى المنتج", unit="fraction"),
                        claim("throughput", "معدل المعالجة", unit="kg/h"),
                        claim("lifecycle-impact", "الأثر البيئي لدورة الحياة")],
            "next_cycle": {"status": "not_physically_validated",
                           "notes": "تحتاج صلاحية إعادة الاستخدام إلى مادة وعملية وشروط وقياسات محددة؛ السجل لا يمنح هذه الصلاحية تلقائيًا."}
        },
        "evidence": [],
        "review": {"status": "unreviewed", "entries": [], "limitations": [
            "فحص بنية السجل وحسابه لا يثبت صحة الوقائع أو أصالة التصميم أو مقدار النَّسَب.",
            "هوية المصرح والمراجع غير موثقة آليًا؛ لا توقيع رقمي أو اعتماد مؤسسي في هذه النسخة."]}
    }


def examples():
    first = base("urn:pqbits:demo:lot-002", "ليبل تدريب: مخرج الدورة الحسابية الأولى", "synthetic_training")
    first["evidence"] = [{"id": "fixture", "kind": "synthetic_fixture", "title": "أرقام تدريب افتراضية من منشئ الأمثلة — ليست نتائج فصل", "locator": "../make_examples.py"}]
    first["provenance"]["design_sources"] = [{"source_id": "urn:pqbits:demo:bookkeeping-protocol:v1", "relation": "implements", "status": "declared", "evidence_refs": ["fixture"]}]
    first["processing"].update(event_id="urn:pqbits:demo:event-001", protocol_id="urn:pqbits:demo:bookkeeping-protocol", protocol_version="1")
    first["processing"]["accounting"] = {
        "basis": "nonreacting_component_mass", "unit": "g", "tolerance": 1e-8,
        "component_scope": "الماء والملح فقط؛ الغياب يعني عدم وجود المكون المصرح به، والمجهول يمثل null",
        "scope_justification": "تمرين حسابي بلا تفاعل أو آلية فصل فيزيائية محددة",
        "inputs": [{"stream_id": "feed-001", "components": {"water": 900.0, "salt": 100.0}}],
        "outputs": [
            {"stream_id": "lot-002", "disposition": "usable_product", "components": {"water": 882.0, "salt": 99.0}},
            {"stream_id": "accounted-001", "disposition": "accounted_unrecovered", "components": {"water": 18.0, "salt": 1.0}}]
    }
    first["processing"]["conditions"] = [claim("process-definition", "نطاق العملية", "ميزان افتراضي للمكونات بلا محاكاة فصل مادي", "text", "computed", ["fixture"])]
    first["review"]["limitations"].append("كل كتلة ومعامل استرداد هنا افتراضي غير معاير؛ لا حدود احتمال واقعية، ولا برهان على فصل الماء والملح أو إعادة تركيبهما.")
    first = pq.seal(first)

    second = copy.deepcopy(first)
    second["identity"].update(record_id="urn:pqbits:demo:lot-003:record-v1", subject_id="urn:pqbits:demo:lot-003", title="ليبل تدريب: تتبع المخرج إلى دورة حسابية ثانية")
    second["processing"]["event_id"] = "urn:pqbits:demo:event-002"
    second["processing"]["accounting"]["inputs"] = [{"stream_id": "feed-002", "source_record": first["identity"]["record_id"], "source_stream": "lot-002", "components": {"water": 882.0, "salt": 99.0}}]
    second["processing"]["accounting"]["outputs"] = [
        {"stream_id": "lot-003", "disposition": "usable_product", "components": {"water": 873.18, "salt": 98.01}},
        {"stream_id": "accounted-002", "disposition": "accounted_unrecovered", "components": {"water": 8.82, "salt": 0.99}}]
    second = pq.seal(second)
    corrected = pq.revise(second, "توضيح عرضي: وصف usable_product تسمية محاسبية داخل المثال ولا يثبت جودة مادية أو صلاحية استعمال.", "مراجع تجريبي افتراضي — ليس شخصًا حقيقيًا", DATE)

    paper = base("urn:pqbits:literature:che-2026-mixed-plastics", "بطاقة استخلاص أدبي: الاحتفاظ بالسلاسل وتحسين متانة خليط البلاستيك", "literature_extraction")
    paper["provenance"]["contributors"] = [
        {"agent": "Yizhen Che; Yuqi Wang; Bijie Li; Zhiqiang Niu", "role": "مؤلفو الدراسة المصدر؛ لم يشاركوا في إنشاء هذه البطاقة ولم يعتمدوا PQ-Bits"},
        {"agent": "ChatGPT / Codex", "role": "استخلاص أولي لعدد محدود من البيانات المرجعية؛ غير معتمد من مؤلفي الدراسة"}]
    # A literature card describes a source; it does not claim to implement its design.
    paper["provenance"]["design_sources"] = []
    paper["evidence"] = [
        {"id": "paper", "kind": "primary_publication", "title": "Che et al. (20 Nov 2026), Chemical upcycling of mixed polyolefins via rapid C–H nitration", "locator": "https://doi.org/10.1038/s41467-026-79649-5"},
        {"id": "si", "kind": "primary_supplement", "title": "Supplementary Information, Table 3 and compression-molding methods", "locator": "https://static-content.springer.com/esm/art%3A10.1038%2Fs41467-026-79649-5/MediaObjects/41467_2026_79649_MOESM1_ESM.pdf"}]
    paper["processing"]["protocol_id"] = "doi:10.1038/s41467-026-79649-5"
    paper["processing"]["conditions"] = [claim("tested-materials", "مواد الخليط المختبر", "LDPE / HDPE / PP / PS؛ منتجات مستعملة مختارة وخليط معلوم؛ لا نفايات بلدية عشوائية", "text", "reported", ["paper"])]
    paper["processing"]["metrics"] += [
        claim("original-toughness", "متانة الخليط غير المعدل حتى الكسر", 0.5, "MJ/m3", "reported", ["paper", "si"], uncertainty="±0.1 SD؛ ثلاث عينات على الأقل"),
        claim("first-toughness", "المتانة في أول تشكيل للمادة المعدلة", 11.3, "MJ/m3", "reported", ["paper", "si"], uncertainty="±2.4 SD؛ ثلاث عينات على الأقل"),
        claim("fifth-toughness", "المتانة عند خامس تشكيل", 9.5, "MJ/m3", "reported", ["si"], uncertainty="±1.2 SD؛ ثلاث عينات على الأقل")]
    paper["processing"]["next_cycle"]["notes"] = "أفادت الدراسة بإعادة تشكيل القطع المختبرة؛ لا يمنح ذلك ضمانًا لخليط آخر. طاقة امتصاص الكسر خاصية ميكانيكية وليست طاقة تشغيل عملية التدوير."
    paper["review"]["limitations"] += [
        "بطاقة استخلاص مرجعي، ليست سجل دفعة مختبرية يملكه المشروع أو تكرارًا مستقلًا للدراسة.",
        "المردود الكامل من الجمع إلى المنتج والطاقة الصناعية والكلفة والأثر البيئي غير محددة بهذه البطاقة؛ لا تستنتج من اختبار المتانة.",
        "لا ينسب وزن كتلي أو نسبة عرفان إلى المؤلفين بسبب نسبة البوليمر في الخليط."]
    return {"training-cycle-1": first, "training-cycle-2": second,
            "training-cycle-2-revision": corrected, "plastics-literature-card": pq.seal(paper)}


if __name__ == "__main__":
    records = examples()
    pq.check_collection(list(records.values()))
    for name, record in records.items():
        pq.write(record, ROOT / "examples" / (name + ".json"))
        path = ROOT / "labels" / (name + "-AR.md")
        path.parent.mkdir(exist_ok=True)
        path.write_text(pq.render(record), encoding="utf-8")
    template = base("urn:pqbits:template:replace-with-unique-id", "قالب فارغ — استبدل الهوية قبل الاستعمال", "literature_extraction")
    template["provenance"]["contributors"] = []
    pq.write(pq.seal(template), ROOT / "template.json")
