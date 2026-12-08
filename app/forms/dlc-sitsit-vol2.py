from datetime import datetime
import re
from typing import List, Union

from wtforms.validators import InputRequired, NumberRange, Optional, Email
from typing import Any, Type, TYPE_CHECKING, Iterable, Tuple, Dict, Collection
from app.email import make_greet_line
from app.form_lib.common_attributes import make_attribute_firstname, make_attribute_lastname, make_attribute_email, \
    make_attribute_allergies, make_attribute_quota, make_attribute_name_consent, make_attribute_privacy_consent, \
    make_attribute_binding_registration_consent
from app.form_lib.drinks import make_attribute_usual_sitsi_drink, make_attribute_usual_sitsi_wine, \
    make_attribute_usual_sitsi_liquor, make_enum_usual_sitsi_drink, make_enum_usual_sitsi_liquor, \
    make_enum_usual_sitsi_wine
from app.form_lib.form_controller import FormController
from app.form_lib.event import Event
from app.form_lib.lib import BaseParticipant
from app.form_lib.quota import Quota
from app.form_lib.form_module import ModuleInfo, make_form_name
from app.form_lib.util import make_types, choices_to_enum, get_quota_choices
from app.form_lib.models import RegistrationModel
from app.form_lib.lib import StringAttribute, EnumAttribute, RadioButtonAttribute, IntAttribute
from app.form_lib.forms import RegistrationForm

# P U B L I C   M O D U L E   I N T E R F A C E   S T A R T
def get_module_info() -> ModuleInfo:
    return _module_info
# P U B L I C   M O D U L E   I N T E R F A C E   E N D

_BASE_PRICE = 8.0
_DLC_PRICES: Dict[str, float] = {
    'ruusuDLC': 50.0,
    'valkokangasDLC': 10.0,
    'pukukoodiDLC': 20.0,
    'raffleDLC': 1.0,
    'titanicDLC': 50.0,
    'pukukoodi2DLC': 10.0,
    'kamikazeDLC': 5.0,
    'polettiDLC': 3.0,
    'muteDLC': 3.0,
    'narikkaDLC': 0.25,
}


class _Controller(FormController):

    def _render_index_view(self, registrations, form: RegistrationForm, nowtime, **extra_template_args) -> Any:
        return super()._render_index_view(
            registrations,
            form,
            nowtime,
            base_price=_BASE_PRICE,
            dlc_prices=_DLC_PRICES,
            otit_ruoka_choices=_OTIT_RUOKA_CHOICES,
            muut_ruoka_choices=_MUUT_RUOKA_CHOICES,
            **extra_template_args,
        )

    def _get_extra_csv_headers(self) -> List[str]:
        return ["Kokonaishinta (€)"]

    def _get_extra_csv_row(self, entry: RegistrationModel) -> List[str]:
        participants = entry.get_required_participants()
        if not participants:
            return ["0.00"]
        return [f"{self._calculate_total_price(participants[0]):.2f}"]

    def _calculate_total_price(self, recipient: BaseParticipant) -> float:
        total = _BASE_PRICE
        for getter in (
            recipient.get_ruoka,
            recipient.get_jalkiruoka,
            recipient.get_lasy,
            recipient.get_miedot,
            recipient.get_kaadot,
            recipient.get_kahviavec,
            recipient.get_ruokajuoma,
        ):
            val = getter()
            if val:
                total += self._extract_price(val)

        for field, price in _DLC_PRICES.items():
            if field == 'raffleDLC':
                raffle_count = recipient.get_raffleDLC() or 0
                total += raffle_count * price
            elif getattr(recipient, f"get_{field}")() == "Kyllä":
                total += price

        return total

    def _get_email_msg(self, recipient: BaseParticipant, model: RegistrationModel, reserve: bool) -> str:

        s = make_greet_line(recipient) + "Olet ilmoittautunut OTiTin DLC-sitseille."

        if reserve:
            s += "\nOlet varasijalla. Jos paikkoja vapautuu, niin sinuun voidaan olla yhteydessä. Säilytä maksutiedot varalta."

        s += "\n\nTilauksesi yhteenveto:\n"
        kokonaishinta = self._calculate_total_price(recipient)

        s += f"Seuratoive: {recipient.get_poytaseura()}\n"
        
        # ---- RUOKAVALINNAT ----
        s += "\nTarjoilut:\n"

        ruokavalinta = recipient.get_ruoka()
        if ruokavalinta:
            s += f"• Ruoka: {ruokavalinta}, Allergiat: {recipient.get_allergies()}\n"

        jalkiruoka = recipient.get_jalkiruoka()
        if jalkiruoka:
            s += f"• Jälkiruoka: {jalkiruoka}\n"

        lasy = recipient.get_lasy()
        if lasy:
            s += f"• Läsy: {lasy}\n"

        miedot = recipient.get_miedot()
        if miedot:
            s += f"• Miedot: {miedot}, Toive: {recipient.get_mietotoive()}\n"

        kaadot = recipient.get_kaadot()
        if kaadot:
            s += f"• Kaadot: {kaadot}\n"

        kahviavec = recipient.get_kahviavec()
        if kahviavec:
            s += f"• Kahviavec: {kahviavec}\n"

        ruokajuoma = recipient.get_ruokajuoma()
        if ruokajuoma:
            s += f"• Ruokajuoma: {ruokajuoma}, Toive: {recipient.get_ruokajuomatoive()}\n"

        # ---- DLC-LISÄT ----
        s += "\nOstetut DLC:t:\n"

        if recipient.get_ruusuDLC() == "Kyllä":
            s += "• Vessel of Ruusu – 50 €\n"
        if recipient.get_valkokangasDLC() == "Kyllä":
            s += "• Screen of Wonders – 10 €\n"
        if recipient.get_pukukoodiDLC() == "Kyllä":
            s += f"• Sitsi Armor Pack – 20 € (Toive: {recipient.get_pukukoodi()})\n"
        if recipient.get_raffleDLC():
            s += f"• Loot Box – {recipient.get_raffleDLC()} x 1€\n"
        if recipient.get_titanicDLC() == "Kyllä":
            s += "• Ultimate Thirst Edition – 50 €\n"
        if recipient.get_pukukoodi2DLC() == "Kyllä":
            s += f"• Workhorse Armor Pack – 10 € (Toive: {recipient.get_pukukoodi2()})\n"
        if recipient.get_kamikazeDLC() == "Kyllä":
            s += "• Kamikaze Wing Challenge – 5 €\n"
        if recipient.get_polettiDLC() == "Kyllä":
            s += "• Pay-to-Sing (Lisäpoletti) – 3 €\n"
        if recipient.get_muteDLC() == "Kyllä":
            s += "• Mute Button / Skip Cutscene – 3 €\n"
        if recipient.get_narikkaDLC() == "Kyllä":
            s += "• Inventory Slot (Narikka) – 0.25 €\n"

        # ---- LOPPUTIEDOT ----
        s += "\nMaksuohjeet:\n"
        s += "Saaja: Oulun Tietoteekkarit ry\n"
        s += "Tilinumero: FI11 7997 7997 9204 70 (Holvi)\n"
        s += f"Summa: {kokonaishinta:.2f} €\n"
        payment_name = self._sanitize_payment_text(
            f"{recipient.get_firstname()} {recipient.get_lastname()}"
        ) or "Osallistuja"
        s += f"Viesti: {payment_name} + DLC-sitsit\n"
        s += "Eräpäivä: 10.12.2026\n"

        s += "\n\nJos tulee kysyttävää, ota yhteyttä soteministeri@otit.fi. Älä vastaa tähän sähköpostiin, se ei mene minnekään!"
            
        return s

    @staticmethod
    def _sanitize_payment_text(text: str) -> str:
        """Poistaa pankin viestikenttään sopimattomat erikoismerkit ja emojit."""
        cleaned = re.sub(r"[^A-Za-zÅÄÖåäöÉéÜü0-9 .,'()\-]", "", text)
        return " ".join(cleaned.split())

    @staticmethod
    def _extract_price(label: str) -> float:
        """Etsii hinnan merkkijonosta kuten 'Roiskeläppä 2.00€'."""
        match = re.search(r"(\d+(?:[.,]\d+)?)\s*€", label)
        return float(match.group(1).replace(',', '.')) if match else 0.0
    
    def _check_form_submit(self, registrations, form: RegistrationForm, event_quotas, nowtime: datetime) -> str:
        msg = super()._check_form_submit(registrations, form, event_quotas, nowtime)
        if msg:
            return msg

        for p in form.get_required_participants():
            allowed = _MUUT_RUOKA_CHOICES if p.get_quota() == 'Muut' else _OTIT_RUOKA_CHOICES
            if p.get_ruoka() not in allowed:
                return 'Valittu ruokavaihtoehto ei vastaa valittua kiintiötä.'

        return ''

    def _find_from_entries(self, entries: Iterable[RegistrationModel], form: RegistrationForm) -> Tuple[bool, str]:
        participants = list(form.get_required_participants()) + list(form.get_optional_participants())

        siipi_vip_choices = _SIIPI_VIP_CHOICES

        bool_dlc_getters = {
            "ruusu": lambda p: p.get_ruusuDLC(),
            "valkokangas": lambda p: p.get_valkokangasDLC(),
            "pukukoodi": lambda p: p.get_pukukoodiDLC(),
            "titanic": lambda p: p.get_titanicDLC(),
            "pukukoodi2": lambda p: p.get_pukukoodi2DLC(),
            "kamikaze": lambda p: p.get_kamikazeDLC(),
            "poletti": lambda p: p.get_polettiDLC(),
            "mute": lambda p: p.get_muteDLC(),
        }

        max_counts = {
            "ruusu": 1,
            "valkokangas": 1,
            "pukukoodi": 1,
            "raffle": 5 * 72,
            "titanic": 1,
            "pukukoodi2": 1,
            "kamikaze": 5,
            "poletti": 20,
            "mute": 3,
            "siipi_vip": 10,
        }

        counts = {key: 0 for key in max_counts}
        registered_counts = {key: 0 for key in max_counts}

        for p in participants:
            for key, getter in bool_dlc_getters.items():
                if getter(p) == "Kyllä":
                    counts[key] += 1
            counts["raffle"] += int(p.get_raffleDLC() or 0)
            if p.get_ruoka() in siipi_vip_choices:
                counts["siipi_vip"] += 1

        for m in entries:
            registered_participants = list(m.get_required_participants()) + list(m.get_optional_participants())
            for p in registered_participants:
                for key, getter in bool_dlc_getters.items():
                    if getter(p) == "Kyllä":
                        registered_counts[key] += 1
                registered_counts["raffle"] += int(p.get_raffleDLC() or 0)
                if p.get_ruoka() in siipi_vip_choices:
                    registered_counts["siipi_vip"] += 1

        for participant in participants:
            firstname = participant.get_firstname()
            lastname = participant.get_lastname()
            email = participant.get_email()

            for m in entries:
                registered_participants = list(m.get_required_participants()) + list(m.get_optional_participants())
                for p in registered_participants:
                    if self._matching_identity(p.get_firstname(), firstname,
                                               p.get_lastname(), lastname,
                                               p.get_email(), email):
                        return True, '{} {} on jo ilmoittautunut.'.format(firstname, lastname)

        for key, max_count in max_counts.items():
            if counts[key] > 0 and registered_counts[key] + counts[key] > max_count:
                return True, f'DLC ({key}) on myyty loppuun'

        return False, ''

_form_name = make_form_name(__file__)

def _get_quotas(registration_start: datetime, registration_end: datetime) -> List[Quota]:
    return [
        Quota('OTiT',   48,   10,   registration_start, registration_end),
        Quota('Muut',   24,   10,   registration_start, registration_end),
    ]


_registration_start = datetime(2026, 12, 2, 13, 37, 0)
_registration_end = datetime(2026, 12, 9, 23, 59, 59)
_quotas = _get_quotas(_registration_start, _registration_end)

_QuotaEnum = choices_to_enum(_form_name, 'quota', get_quota_choices(_quotas))

"""
Tarjoilut valinnat
"""
_OTIT_RUOKA_CHOICES = [
    "Ei siipiä 0.00€",
    "Siivet 0.00€",
    "Siipi Gourmet (siivet + lisukkeet) 2.00€",
    "Siipi VIP (siivet + lisukkeet + First Class Delivery) 7.00€",
]
_MUUT_RUOKA_CHOICES = [
    "Ei siipiä 0.00€",
    "Siivet 3.00€",
    "Siipi Gourmet (siivet + lisukkeet) 5.00€",
    "Siipi VIP (siivet + lisukkeet + First Class Delivery) 10.00€",
]
_SIIPI_VIP_CHOICES = {
    "Siipi VIP (siivet + lisukkeet + First Class Delivery) 7.00€",
    "Siipi VIP (siivet + lisukkeet + First Class Delivery) 10.00€",
}
_RuokaEnum = choices_to_enum(_form_name, 'ruoka', [
    *_OTIT_RUOKA_CHOICES,
    *[c for c in _MUUT_RUOKA_CHOICES if c not in _OTIT_RUOKA_CHOICES],
])
_JalkiruokaEnum = choices_to_enum(_form_name, 'jälkiruoka', ["Kahvi + maito 0.00€", "Pulla kahvit 0.50€"])
_LasyEnum = choices_to_enum(_form_name, 'läsy', ["N/A 0.00€", "Läsy 0.50€"])
_MiedotEnum = choices_to_enum(_form_name, 'miedot', ["N/A 0.00€", "Perus sitsijuoma 3.00€"])
_KaadotEnum = choices_to_enum(_form_name, 'kaadot', ["N/A 0.00€", "Maistuu maistuu 1.50€"])
_KahviavecEnum = choices_to_enum(_form_name, 'kahviavec', ["N/A 0.00€", "Maistuu maistuu 1.50€"])
_RuokajuomaEnum = choices_to_enum(_form_name, 'ruokajuoma', ["N/A 0.00€", "DIY-tier 1.00€", "Normi-tier 2.00€"])

"""
DLC - valinnat
"""
_RuusuDLC = choices_to_enum(_form_name, 'ruusu DLC', ["Ei", "Kyllä"])
_ValkokangasDLC = choices_to_enum(_form_name, 'valkokangas DLC' , ["Ei", "Kyllä"])
_PukukoodiDLC = choices_to_enum(_form_name, 'pukukoodi DLC', ["Ei", "Kyllä"])
_TitanicDLC = choices_to_enum(_form_name, 'titanic DLC', ["Ei", "Kyllä"])
_PukukoodiDLC2 = choices_to_enum(_form_name, 'työvoima pukukoodi', ["Ei", "Kyllä"])
_KamikazeDLC = choices_to_enum(_form_name, 'kamikaze DLC', ["Ei", "Kyllä"])
_PolettiDLC = choices_to_enum(_form_name, 'poletti DLC', ["Ei", "Kyllä"])
_MuteDLC = choices_to_enum(_form_name, 'mute DLC', ["Ei", "Kyllä"])
_NarikkaDLC = choices_to_enum(_form_name, 'narikka DLC', ["Ei", "Kyllä"])

participant_attributes = [


make_attribute_quota(_QuotaEnum, validators=[InputRequired()]),
    StringAttribute('firstname', 'Etunimi', 'Etunimi', 50, **{"validators": [InputRequired()]}),
    StringAttribute('lastname', 'Sukunimi', 'Sukunimi', 50, **{"validators": [InputRequired()]}),
    StringAttribute('email', 'Sähköposti', 'Sähköposti', 50, **{"validators": [Email(), InputRequired()]}),
    StringAttribute("poytaseura", "Pöytäseuratoive", "Pöytäseuratoive", 60),
    # Tarjoilut
    RadioButtonAttribute('ruoka', 'Ruoka', 'Ruoka', _RuokaEnum, 0, **{"choices":_RuokaEnum, "validators":[InputRequired()]}),
    RadioButtonAttribute('jalkiruoka', 'Jälkiruoka', 'JälkiRuoka', _JalkiruokaEnum, 0, **{"choices":_JalkiruokaEnum, "validators":[InputRequired()]}),
    RadioButtonAttribute('kahviavec', 'Kahviavec', 'Kahviavec', _KahviavecEnum, 0, **{"choices":_KahviavecEnum, "validators":[InputRequired()]}),
    RadioButtonAttribute('lasy', 'Läsy', 'Läsy', _LasyEnum, 0, **{"choices":_LasyEnum, "validators":[InputRequired()]}),
    RadioButtonAttribute('miedot', 'Miedot', 'Miedot', _MiedotEnum, 0, **{"choices":_MiedotEnum, "validators":[InputRequired()]}),
    StringAttribute("mietotoive", "Juomatoive", "Juomatoive", 60),
    RadioButtonAttribute('kaadot', 'Kaadot', 'Kaadot', _KaadotEnum, 0, **{"choices":_KaadotEnum, "validators":[InputRequired()]}),
    RadioButtonAttribute('ruokajuoma', 'Ruokajuoma', 'Ruokajuoma', _RuokajuomaEnum, 0, **{"choices":_RuokajuomaEnum, "validators":[InputRequired()]}),
    StringAttribute("ruokajuomatoive", "Ruokajuomatoive", "Juomatoive", 60),
    StringAttribute('allergies', 'Erityisruokavaliot tai allergiat', 'Erityisruokavaliot', 200),
    # DLC
    RadioButtonAttribute('ruusuDLC', 'Ruusu-DLC', 'Ruusu-DLC', _RuusuDLC, 0, **{"choices":_RuusuDLC, "validators":[InputRequired()]}),
    RadioButtonAttribute('valkokangasDLC', 'Valkokangas-DLC', 'Valkokangas-DLC', _ValkokangasDLC, 0, **{"choices":_ValkokangasDLC, "validators":[InputRequired()]}),
    RadioButtonAttribute('pukukoodiDLC', 'Pukukoodi-DLC', 'Pukukoodi-DLC', _PukukoodiDLC, 0, **{"choices":_PukukoodiDLC, "validators":[InputRequired()]}),
    StringAttribute('pukukoodi', 'Sitsien pukukoodi', 'Sitsien pukukoodi', 200),
    RadioButtonAttribute('pukukoodi2DLC', 'Työvoiman pukukoodi -DLC', 'Työvoiman Pukukoodi -DLC', _PukukoodiDLC2, 0, **{"choices":_PukukoodiDLC2, "validators":[InputRequired()]}),
    StringAttribute('pukukoodi2', 'Työvoiman pukukoodi', 'Työvoiman pukukoodi', 200),
    IntAttribute('raffleDLC', 'Raffle-DLC', 'Raffle-DLC', **{"validators":[Optional(), NumberRange(min=0, max=5, message="Max 5")]}),
    RadioButtonAttribute('titanicDLC', 'Titanikki-DLC', 'Titanikki-DLC', _TitanicDLC, 0, **{"choices":_TitanicDLC, "validators":[InputRequired()]}),
    RadioButtonAttribute('kamikazeDLC', 'Kamikaze Wing Challenge', 'Kamikaze-DLC', _KamikazeDLC, 0, **{"choices":_KamikazeDLC, "validators":[InputRequired()]}),
    RadioButtonAttribute('polettiDLC', 'Pay-to-Sing (Lisäpoletti)', 'Lisäpoletti-DLC', _PolettiDLC, 0, **{"choices":_PolettiDLC, "validators":[InputRequired()]}),
    RadioButtonAttribute('muteDLC', 'Mute Button / Skip Cutscene', 'Mute-DLC', _MuteDLC, 0, **{"choices":_MuteDLC, "validators":[InputRequired()]}),
    RadioButtonAttribute('narikkaDLC', 'Inventory Slot (Narikka)', 'Narikka-DLC', _NarikkaDLC, 0, **{"choices":_NarikkaDLC, "validators":[InputRequired()]})
]

optional_participant_attributes = []
other_attributes = [
    make_attribute_name_consent(),
    make_attribute_privacy_consent("", validators=[InputRequired()]),
    make_attribute_binding_registration_consent("", validators=[InputRequired()])
]

_types = make_types(participant_attributes, [], other_attributes, 1, 0, _form_name)

_event = Event('DLC-sitsit VOL.2', _registration_start, _registration_end, _quotas, _types.asks_name_consent(), hide_title=True)
_module_info = ModuleInfo(_Controller, True, _form_name, _event, _types)

