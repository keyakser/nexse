"""A DRAFT consent text so the flow can be developed and demonstrated.

[LEGAL_REVIEW_NEEDED] This text must be reviewed by a lawyer and replaced by a
new ConsentVersion before public launch. Kurdish, Arabic and Persian versions
must be written by human translators.
"""

import datetime

from django.db import migrations

TODO = "[TRANSLATION_NEEDED]"

EN = """[DRAFT – LEGAL_REVIEW_NEEDED]

Before you record, please read this.

• Your voice is personal data. People who know you may recognise it, even without your name.
• We do not ask for your name, phone number, photo or exact location. We store the province and district your speech comes from, and only what you choose to tell us.
• A district is shown on the map only after at least {k} people from there have taken part. Until then, your recordings are shown as "somewhere in" your province, or not at all.
• Two volunteers check each recording before it is published.
• Nobody is paid and the data is never sold.

You choose:
(a) Publish my recordings on the map. This is required to take part.
(b) Include my recordings in the open dataset under {license}. Optional. Copies that people have already downloaded cannot be recalled later.
(c) Allow my recordings to be used to train open speech models. Optional.

After you submit, you get a secret withdrawal link. With it you can delete your recordings at any time, without an account. Withdrawing removes them from the website immediately and from all future dataset releases.

Operator: {operator}. Contact: {contact}."""

TR = """[TASLAK – HUKUKİ İNCELEME GEREKLİ]

Kayda başlamadan önce lütfen okuyun.

• Sesiniz kişisel veridir. Sizi tanıyan insanlar, adınız olmasa da sesinizi tanıyabilir.
• Adınızı, telefon numaranızı, fotoğrafınızı veya tam konumunuzu sormuyoruz. Konuşmanızın geldiği il ve ilçeyi ve yalnızca sizin paylaşmayı seçtiklerinizi saklıyoruz.
• Bir ilçe, oradan en az {k} kişi katılmadan haritada gösterilmez. O zamana kadar kayıtlarınız ilinizin "içinde bir yer" olarak gösterilir ya da hiç gösterilmez.
• Her kayıt yayımlanmadan önce iki gönüllü tarafından kontrol edilir.
• Kimseye ödeme yapılmaz ve veriler asla satılmaz.

Siz seçersiniz:
(a) Kayıtlarım haritada yayımlansın. Katılmak için zorunludur.
(b) Kayıtlarım {license} lisansıyla açık veri setine eklensin. İsteğe bağlı. İnsanların daha önce indirdiği kopyalar sonradan geri çağrılamaz.
(c) Kayıtlarım açık konuşma modellerinin eğitiminde kullanılabilsin. İsteğe bağlı.

Gönderdikten sonra gizli bir geri çekme bağlantısı alırsınız. Bununla kayıtlarınızı hesap gerekmeden istediğiniz zaman silebilirsiniz. Geri çekme, kayıtlarınızı siteden hemen ve gelecekteki tüm veri seti sürümlerinden kaldırır.

İşletmeci: {operator}. İletişim: {contact}."""


def seed(apps, schema_editor):
    ConsentVersion = apps.get_model("core", "ConsentVersion")
    if ConsentVersion.objects.exists():
        return
    texts = {"en": EN, "tr": TR}
    for code in ("kmr", "ckb", "zza", "ar", "fa"):
        texts[code] = TODO
    ConsentVersion.objects.create(
        version="0-draft", effective_from=datetime.date(2026, 12, 8), texts=texts, is_current=True
    )


class Migration(migrations.Migration):
    dependencies = [("core", "0002_seed_varieties")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
