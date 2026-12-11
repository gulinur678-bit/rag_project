"""Generate the sample company PDFs used for demos and retrieval evaluation."""

from pathlib import Path

from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

OUTPUT_DIR = Path(__file__).resolve().parents[1] / "eval" / "sample_pdfs"


def styles():
    base = getSampleStyleSheet()
    base.add(
        ParagraphStyle(
            name="BodyUZ",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=10.5,
            leading=16,
            alignment=TA_JUSTIFY,
            spaceAfter=8,
        )
    )
    base.add(
        ParagraphStyle(
            name="TitleUZ",
            parent=base["Title"],
            fontSize=20,
            leading=26,
            spaceAfter=16,
        )
    )
    base.add(
        ParagraphStyle(
            name="H2UZ",
            parent=base["Heading2"],
            fontSize=13,
            leading=18,
            spaceBefore=12,
            spaceAfter=6,
        )
    )
    return base


def build_pdf(
    filename: str,
    title: str,
    sections: list[tuple[str, list[str]]],
    page_breaks=(),
) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(OUTPUT_DIR / filename),
        pagesize=A4,
        topMargin=22 * mm,
        bottomMargin=20 * mm,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        title=title,
        author="Bilim AI demo",
    )
    sheet = styles()
    story: list = [
        Paragraph("BILIM AI — ICHKI HUJJATLAR", sheet["BodyText"]),
        Spacer(1, 8),
        Paragraph(title, sheet["TitleUZ"]),
        Paragraph(
            "Ushbu hujjat faqat kompaniya xodimlari uchun mo'ljallangan. "
            "Hujjat namunaviy maqsadda yaratilgan.",
            sheet["BodyUZ"],
        ),
        Spacer(1, 10),
    ]

    for number, (heading, paragraphs) in enumerate(sections):
        story.append(Paragraph(f"{number + 1}. {heading}", sheet["H2UZ"]))
        for text in paragraphs:
            story.append(Paragraph(text, sheet["BodyUZ"]))
        if number in page_breaks:
            story.append(PageBreak())

    doc.build(story)
    print(f"  created {OUTPUT_DIR / filename}")


def main() -> None:
    build_pdf(
        "ichki_tartib_qoidalari.pdf",
        "Xodimlar uchun ichki tartib qoidalari",
        [
            (
                "Ish vaqti",
                [
                    "Kompaniyada ish haftasi dushanba kunidan juma kunigacha davom etadi. "
                    "Standart ish vaqti 09:00 dan 18:00 gacha belgilangan.",
                    "Tushlik tanaffusi har kuni 13:00 dan 14:00 gacha beriladi. "
                    "Tanaffus vaqti ish vaqtiga kirmaydi.",
                    "Bayram va dam olish kunlari O'zbekiston Respublikasi mehnat "
                    "qonunchiligiga muvofiq belgilanadi.",
                ],
            ),
            (
                "Masofadan ishlash",
                [
                    "Xodim haftada 2 kungacha masofadan ishlashi mumkin. Masofaviy ish "
                    "kunlari bevosita rahbar bilan oldindan kelishilishi shart.",
                    "Masofadan ishlash paytida xodim ish vaqti davomida aloqada bo'lishi "
                    "va ichki tizimlarga faqat kompaniya VPN orqali ulanishi kerak.",
                ],
            ),
            (
                "Davomat va kechikish",
                [
                    "Ish kunining boshlanishidan 15 daqiqadan ortiq kechikish sababsiz "
                    "kechikish hisoblanadi. Sababsiz kechikishlar bo'lim rahbariga "
                    "xabar qilinadi.",
                    "Ishga kelmaslik yoki erta ketish zarur bo'lsa, xodim kamida 2 soat "
                    "oldin bevosita rahbarni xabardor qilishi kerak.",
                ],
            ),
        ],
    )

    build_pdf(
        "tatil_siyosati.pdf",
        "Ta'til va dam olish siyosati",
        [
            (
                "Yillik ta'til",
                [
                    "Xodimga har yili kamida 24 ish kuni haq to'lanadigan yillik ta'til "
                    "beriladi. Ta'til kunlari xodimning ish grafigi va bo'lim ehtiyojlarini "
                    "hisobga olgan holda belgilanadi.",
                    "Ta'til uchun ariza kamida 14 kalendar kun oldin elektron tizim orqali "
                    "topshirilishi kerak. Rahbar arizani 3 ish kuni ichida ko'rib chiqadi.",
                    "Foydalanilmagan ta'tilning 10 kungacha bo'lgan qismi keyingi yilga "
                    "o'tkazilishi mumkin.",
                ],
            ),
            (
                "Kasallik va sababli yo'qlik",
                [
                    "Kasallik sababli ishga kelmagan xodim birinchi ish kunida rahbarga "
                    "xabar berishi va tibbiy muassasadan olingan kasallik varaqasini "
                    "taqdim etishi kerak.",
                    "Oila a'zosining vafoti yoki yaqin qarindoshning og'ir kasalligi "
                    "sababli 3 ish kunigacha haq to'lanadigan qisqa muddatli ta'til beriladi.",
                ],
            ),
            (
                "Ishlamaydigan dam olish kunlari",
                [
                    "Rasmiy dam olish kunlari kompaniya taqvimida e'lon qilinadi. Dam olish "
                    "kunida ishlashga faqat xodimning yozma roziligi va rahbarning buyrug'i "
                    "asosida yo'l qo'yiladi.",
                ],
            ),
        ],
        page_breaks=(1,),
    )

    build_pdf(
        "malumotlar_xavfsizligi.pdf",
        "Ma'lumotlar xavfsizligi siyosati",
        [
            (
                "Parollar va autentifikatsiya",
                [
                    "Tizim parollari kamida 12 belgidan iborat bo'lishi, katta va kichik "
                    "harflar, raqamlar hamda maxsus belgilarni o'z ichiga olishi kerak.",
                    "Parollar har 90 kunda almashtirilishi shart. Oxirgi uchta parolni "
                    "qayta ishlatish taqiqlanadi.",
                    "Barcha xodimlar uchun ikki bosqichli autentifikatsiya (MFA) majburiy.",
                ],
            ),
            (
                "Tarmoq va qurilmalar",
                [
                    "Kompaniya tizimlariga ulanish faqat korporativ VPN orqali amalga "
                    "oshirilishi kerak. Umumiy Wi-Fi tarmoqlarida VPNsiz ishlash taqiqlanadi.",
                    "Maxfiy hujjatlarni shaxsiy qurilmalarga ko'chirish yoki shaxsiy "
                    "bulutli xizmatlarga yuklash qat'iyan taqiqlanadi.",
                    "Noutbuk ekrani ish joyidan uzoqlashganda qulflanishi (Win+L yoki "
                    "Control+Command+Q) talab qilinadi.",
                ],
            ),
            (
                "Insidentlarni xabar qilish",
                [
                    "Ma'lumotlar sizib chiqishi, fishing xati yoki shubhali faoliyat "
                    "aniqlansa, xodim 1 soat ichida xavfsizlik jamoasiga xabar berishi shart.",
                    "Insident haqida xabar bergan xodim javobgarlikka tortilmaydi; aksincha, "
                    "tezkor xabar berish xavfni kamaytiradi.",
                ],
            ),
        ],
        page_breaks=(1,),
    )

    build_pdf(
        "xarajatlarni_qoplash.pdf",
        "Xarajatlarni qoplash siyosati",
        [
            (
                "Komandirovka xarajatlari",
                [
                    "Toshkent shahrida mehmonxona xarajati bir sutkada 700 000 so'mdan, "
                    "viloyatlarda esa 500 000 so'mdan oshmasligi kerak.",
                    "Aviabiletlar iqtisod klassida xarid qilinadi. Biznes klass faqat "
                    "6 soatdan ortiq reyslar uchun rahbar ruxsati bilan qoplanadi.",
                ],
            ),
            (
                "Transport va ovqatlanish",
                [
                    "Taksi xarajatlari soat 23:00 dan 06:00 gacha, shuningdek og'ir yuk "
                    "yoki jamoa bilan sayohatda qoplanadi. Boshqa holatlarda jamoat "
                    "transportidan foydalanish tavsiya etiladi.",
                    "Kunlik ovqatlanish limiti 80 000 so'mni tashkil qiladi. Chek yoki "
                    "elektron kvitansiya bo'lmasa, xarajat qoplanmaydi.",
                ],
            ),
            (
                "Hisobot topshirish",
                [
                    "Xarajatlar hisoboti komandirovkadan qaytgandan keyin 5 ish kuni "
                    "ichida moliya bo'limiga topshirilishi kerak.",
                    "Har bir xarajat uchun chek, kvitansiya yoki boshqa tasdiqlovchi hujjat "
                    "ilova qilinishi shart.",
                ],
            ),
        ],
    )


if __name__ == "__main__":
    main()
