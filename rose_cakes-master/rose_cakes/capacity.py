"""One baker, so only a few cakes per pickup day (3 by default, changed in Site Settings)."""
from datetime import timedelta

from django.db.models import Count, Sum

from .models import CustomCakeRequest, OrderItem, SiteSettings

DEFAULT_LIMIT = 3
LOOK_AHEAD = 90  # days


def daily_limit():
    s = SiteSettings.get_settings()
    return s.max_cakes_per_day if s else DEFAULT_LIMIT


def booked(start, end):
    """{date: cakes already taken}. Waiting orders count too; a rejected order frees its place.
    A custom cake counts as one once the price is sent."""
    taken = {}
    rows = (OrderItem.objects.exclude(order__status='cancelled').filter(order__pickup_date__range=(start, end))
            .values_list('order__pickup_date').annotate(n=Sum('quantity')))
    custom = (CustomCakeRequest.objects.filter(status__in=['quoted', 'done'], pickup_date__range=(start, end))
              .values_list('pickup_date').order_by('pickup_date').annotate(n=Count('id')))
    for day, n in [*rows, *custom]:
        taken[day] = taken.get(day, 0) + n
    return taken


def free_days(start, cakes=1):
    """(first day with room for this many cakes or None, full days in the next two weeks)."""
    limit, taken = daily_limit(), booked(start, start + timedelta(days=LOOK_AHEAD))
    days = [start + timedelta(days=i) for i in range(LOOK_AHEAD + 1)]
    first = next((d for d in days if taken.get(d, 0) + cakes <= limit), None)
    return first, [d for d in days[:14] if taken.get(d, 0) + cakes > limit]


def check_day(day, cakes, earliest):
    """'' when there is room that day, else a message with the next free day."""
    limit = daily_limit()
    left = limit - booked(day, day).get(day, 0)
    if cakes <= left:
        return ''
    if left > 0:
        why = f"{day:%a %d %b} has room for only {left} more cake{'s' if left > 1 else ''}."
    else:
        why = f"{day:%a %d %b} is fully booked."
    first, _ = free_days(max(day, earliest), cakes)
    then = f" The next free day is {first:%a %d %b}." if first else ''
    return f"Sorry, {why} We bake only {limit} cakes a day.{then}"
