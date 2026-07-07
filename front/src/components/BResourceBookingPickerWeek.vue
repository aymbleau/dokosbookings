<script setup lang="ts">
import { addDays, formatDate, midnight } from "@/composables/datetime";
import { isGuest } from "@/composables/session";
import { useFirstDayOfWeek } from "@/composables/settings";
import { useBookingCustomForm } from "@/composables/useBookingCustomForm";
import { refreshCart } from "@/composables/useCart";
import { useSelectedCustomer } from "@/composables/useCustomer";
import { BButton, BDatePicker, BIconCard } from "@/dokos-ui";
import { booking_resource_t } from "@/types";
import { createResource } from "frappe-ui";
import { computed, nextTick, ref, toRef } from "vue";
import BResourceSlotCustomForm from "./BResourceSlotCustomForm.vue";
import BFeatureWall from "./util/BFeatureWall.vue";

const props = defineProps<{ resource: booking_resource_t }>();
const uom = defineModel<string>("uom");

const bookingStart = defineModel<Date>("bookingStart", {
  default: () => null,
  required: false,
});
const bookingEnd = defineModel<Date>("bookingEnd", {
  default: () => null,
  required: false,
});

// 0 = Sunday … 6 = Saturday, matching vue-datepicker's `week-start`.
const weekStart = useFirstDayOfWeek();

// Bookable weekdays come from this UOM's own availability calendar, not the
// union of every price's calendar.
const availableWeekdays = computed(
  () => props.resource.prices?.find((p) => p.from_uom === uom.value)?.available_weekdays || [],
);
const availableSet = computed(
  () => new Set(availableWeekdays.value.length ? availableWeekdays.value : [0, 1, 2, 3, 4, 5, 6]),
);
// Grey out the closed days; the bar is trimmed to the open days via CSS below.
const disabledWeekDays = computed(() =>
  [0, 1, 2, 3, 4, 5, 6].filter((d) => !availableSet.value.has(d)),
);

function startOfWeek(date: Date): Date {
  const d = midnight(date);
  const diff = (d.getDay() - weekStart.value + 7) % 7;
  return addDays(d, -diff);
}

const justBooked = ref(false);

// week-picker gives one-click week selection and a native week-aligned hover
// preview. Its v-model is [weekStart, weekEnd]; the setter snaps any click to
// its calendar week, and the getter renders that week. Billing uses the whole
// calendar week — the backend snaps server-side regardless.
const weekRange = computed<Date[] | null>({
  get() {
    if (!bookingStart.value) return null;
    const ws = startOfWeek(bookingStart.value);
    const open = [];
    for (let i = 0; i < 7; i++) {
      const d = addDays(ws, i);
      if (availableSet.value.has(d.getDay())) open.push(d);
    }
    return open.length ? [open[0], open[open.length - 1]] : null;
  },
  set(val) {
    justBooked.value = false;
    const picked = (Array.isArray(val) ? val : [val]).filter(Boolean) as Date[];
    if (!picked.length) {
      [bookingStart.value, bookingEnd.value] = [null, null];
      return;
    }
    const ws = startOfWeek(picked[0]);
    bookingStart.value = midnight(ws);
    bookingEnd.value = midnight(addDays(ws, 7));
  },
});

// First and last bookable day within the selected week, for display.
const bookableRange = computed(() => {
  if (!bookingStart.value) return null;
  const days = [];
  for (let i = 0; i < 7; i++) {
    const d = addDays(startOfWeek(bookingStart.value), i);
    if (availableSet.value.has(d.getDay())) days.push(d);
  }
  return days.length ? { first: days[0], last: days[days.length - 1] } : null;
});

const resBook = createResource({
  url: "bookings.ui.api.book_new_slot",
});

const customForm = useBookingCustomForm(toRef(props, "resource"));

async function book() {
  await resBook.fetch({
    start: bookingStart.value,
    end: bookingEnd.value,
    // Resolve by resource name — website_item no longer exists after the
    // webshop dissociation (book_new_slot accepts name/item/route).
    web_item: props.resource.name,
    uom: uom.value,
    skip_cart: true, // TODO
    with_credits: false, // TODO
    customer: useSelectedCustomer().value,
    extras: customForm.values,
  });
  [bookingStart.value, bookingEnd.value] = [null, null];
  refreshCart();
  nextTick(() => {
    justBooked.value = true;
  });
}
</script>

<template>
  <div class="flex flex-wrap gap-4 justify-center">
    <div class="basis-[400px] max-md:grow flex flex-col gap-4 items-center">
      <BDatePicker
        v-model="weekRange"
        :range="{ autoRange: 6, noDisabledRange: false }"
        multi-calendars
        :week-start="weekStart"
        :disabled-week-days="disabledWeekDays"
        :min-date="midnight(new Date())"
      />
    </div>
    <BFeatureWall
      :enabled="isGuest()"
      class="basis-[400px] grow p-6 border rounded flex flex-col gap-4"
    >
      <template #warning>
        <span><u>Connectez-vous</u> pour réserver ce créneau</span>
      </template>
      <BIconCard v-if="!bookableRange" icon="help-circle">
        Cliquez sur une semaine dans le calendrier pour la sélectionner.
      </BIconCard>

      <BIconCard v-else icon="calendar">
        <div class="space-y-2">
          <strong> Semaine sélectionnée </strong>
          <div class="text-2xl">
            Du
            <span class="font-medium">{{ formatDate(bookableRange.first) }}</span>
            <br />
            au
            <span class="font-medium">{{ formatDate(bookableRange.last) }}</span>
          </div>
        </div>
      </BIconCard>

      <BResourceSlotCustomForm v-if="bookableRange" :customForm="customForm" />

      <BButton
        v-if="bookableRange && customForm.valid"
        @click="book"
        :loading="resBook.loading"
        size="xl"
        theme="black"
        trailing-icon="arrow-right"
      >
        Ajouter ce créneau à mon panier
      </BButton>

      <BButton
        v-if="justBooked"
        :to="{ name: 'Cart' }"
        size="xl"
        theme="green"
        trailing-icon="check"
      >
        <span>
          <span class="bg-white/20 px-2 py-1 rounded-full">Ajouté !</span>
          Voir mon panier
        </span>
      </BButton>
    </BFeatureWall>
  </div>
</template>

<style scoped>
/* autoRange selects the open-day span in one click, but its hover preview is a
   raw 7-day span from the pointer (crosses closed days and the next week) and
   restyles whatever it overlaps — including the selected bar. Neutralise that
   preview, then add a week-aligned subtle hover below. Selected cells
   (dp__range_*) keep their background so the bar shape stays stable on hover. */
:deep(.dp__cell_auto_range),
:deep(.dp__cell_auto_range_start),
:deep(.dp__cell_auto_range_end) {
  border-color: transparent !important;
}
:deep(.dp__cell_auto_range:not(.dp__range_start):not(.dp__range_between):not(.dp__range_end)),
:deep(.dp__cell_auto_range_start:not(.dp__range_start):not(.dp__range_between):not(.dp__range_end)),
:deep(.dp__cell_auto_range_end:not(.dp__range_start):not(.dp__range_between):not(.dp__range_end)) {
  background-color: transparent !important;
}
/* The standard single-cell hover paints over the bar (a hole in the highlight)
   and gives per-cell feedback we don't want; drop it in favour of the row hover. */
:deep(.dp__cell_inner.dp__date_hover),
:deep(.dp__cell_inner.dp__date_hover_start),
:deep(.dp__cell_inner.dp__date_hover_end) {
  background: transparent !important;
}
/* Subtle, week-aligned hover: a calendar row is one week. */
:deep(.dp__calendar_row:hover .dp__cell_inner:not(.dp__cell_disabled):not(.dp__range_start):not(.dp__range_between):not(.dp__range_end)) {
  background-color: var(--theme-primary-light, #e3f0fc) !important;
}
</style>
