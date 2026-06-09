from django.db.models.functions import Lower, Trim
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import BlacklistedCompany, Vacancy


@receiver(post_save, sender=BlacklistedCompany)
def blacklist_company_vacancies(
    sender,
    instance: BlacklistedCompany,
    **kwargs,
) -> None:
    normalized = instance.name.strip().lower()
    if not normalized:
        return
    Vacancy.objects.annotate(company_normalized=Lower(Trim("company"))).filter(
        company_normalized=normalized
    ).update(blacklisted=True)
