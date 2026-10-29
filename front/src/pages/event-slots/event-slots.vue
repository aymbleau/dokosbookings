<script setup lang="ts">
import { formatDateTimeRange } from "@/composables/datetime";
import { BAlert, BHeader, BLayout, BLayoutPage } from "@/dokos-ui";
import { createResource } from "frappe-ui";
import { reactive, ref } from "vue";

import type { Calendar, CalendarOptions } from "@fullcalendar/core";
import frFrLocale from "@fullcalendar/core/locales/fr";
import dayGridPlugin from "@fullcalendar/daygrid";
import listPlugin from "@fullcalendar/list";
import timeGridPlugin from "@fullcalendar/timegrid";
import FullCalendar from "@fullcalendar/vue3";
import BEventSlotBadge from "./BEventSlotBadge.vue";
import BEventSlotMyBookings from "./BEventSlotMyBookings.vue";
import BEventSlotRegistrationDialog from "./BEventSlotRegistrationDialog.vue";
import { Resource } from "@/types";

const isMobile = window.matchMedia("(max-width: 768px)").matches;

const res: Resource<any[]> = createResource({
  url: "bookings.bookings.doctype.event_slot.event_slot.get_available_slots",
  onSuccess: () => {
    const events = res.data;
    const [mn, mx] = getMinMaxTimes(events || []);

    options.slotMinTime = mn;
    options.slotMaxTime = mx;
    options.events = events || [];
  },
});

const cal = ref<{ getApi(): Calendar }>();
const myBookings = ref<{ reload(): void }>();

function onRegistered() {
  res.reload();
  myBookings.value?.reload();
}

const viewType = ref();
const dialog = reactive({
  show: false,
  event: null,
});

const options = reactive<CalendarOptions>({
  events: [] as any[],
  locale: frFrLocale,

  plugins: [dayGridPlugin, timeGridPlugin, listPlugin],
  initialView: isMobile ? "listWeek" : "dayGridMonth",
  contentHeight: "auto",
  headerToolbar: {
    left: isMobile ? "" : "dayGridMonth,timeGridWeek,listWeek",
    center: "title",
    right: "prev,next",
  },
  buttonText: {
    listWeek: "Liste",
  },

  weekends: true,
  showNonCurrentDates: true,
  displayEventTime: false,
  editable: false,
  selectable: false,

  // locale: this.get_locale(),
  // firstDay: this.get_first_day(),
  // timeZone: this.get_time_zone(),
  // initialDate: this.get_initial_date(),

  allDayContent: "",
  // noEventsContent: __("No events to display"),
  // selectAllow:
  // validRange:
  // dateClick:
  // eventClick:
  // datesSet:
  // eventClassNames: "",
  // eventMinHeight: 10,
  slotMinTime: "09:00:00",
  slotMaxTime: "19:00:00",
  allDaySlot: false,

  eventClick: (arg) => {
    dialog.event = arg.event;
    dialog.show = true;
  },
  viewDidMount: (arg) => (viewType.value = arg.view.type),
  datesSet: (arg) => {
    res.fetch({
      start: arg.startStr,
      end: arg.endStr,
    });
  },
});

const formatHms = (str: string) => {
  return new Date(str).toTimeString().slice(0, 8);
};
function getMinMaxTimes(events: Array<any>, opts = { min: null, max: null }) {
  const minTimes = [];
  const maxTimes = [];

  for (const event of events) {
    if (!event.allDay) {
      const a = formatHms(event.start);
      const b = formatHms(event.end);
      if (a > b) {
        minTimes.push("00:00:00");
        maxTimes.push("24:00:00");
        break;
      }
      minTimes.push(a);
      maxTimes.push(b);
    }
  }

  if (opts.min) {
    minTimes.push(opts.min);
  }
  if (opts.max) {
    maxTimes.push(opts.max);
  }

  const roundTime = (time, func = Math.round) => {
    let [hour, minute] = time.split(":");
    minute = func(minute / 15) * 15;
    if (minute === 60) {
      hour++;
      minute = 0;
    }
    hour = hour.toString().padStart(2, "0");
    minute = minute.toString().padStart(2, "0");
    return `${hour}:${minute}:00`;
  };

  let slotMinTime = "09:00:00";
  let slotMaxTime = "19:00:00";
  if (minTimes.length) {
    const minTime = minTimes.sort()[0];
    slotMinTime = roundTime(minTime, Math.floor);
  }
  if (maxTimes.length) {
    const maxTime = maxTimes.sort()[maxTimes.length - 1];
    slotMaxTime = roundTime(maxTime, Math.ceil);
  }
  return [slotMinTime, slotMaxTime];
}
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Postes d'événement" />

      <main class="select-none" :class="res.loading && ['cursor-wait', 'opacity-70', 'transition-all']">
        <BAlert theme="gray" icon="help-circle" class="mb-4">
          Cliquez sur un Poste d'événement pour afficher les options
          d'inscription.
        </BAlert>

        <BEventSlotMyBookings
          ref="myBookings"
          @select="(start) => cal?.getApi().gotoDate(start)"
        />

        <BEventSlotRegistrationDialog
          @done="onRegistered"
          v-model:show="dialog.show"
          :title="dialog.event?.title"
          :id="dialog.event?.id"
          :me="dialog.event?.extendedProps.booked_by_user"
          :avail="dialog.event && dialog.event.extendedProps.booked_slots < dialog.event.extendedProps.available_slots"
        >
          <template v-if="dialog.event">
            <div>
              <BEventSlotBadge
                :n="dialog.event.extendedProps.booked_slots"
                :total="dialog.event.extendedProps.available_slots"
                :me="dialog.event.extendedProps.booked_by_user"
              />
              <span class="ml-2">
                {{
                  formatDateTimeRange(
                    new Date(dialog.event.start),
                    new Date(dialog.event.end),
                  )
                }}
              </span>
            </div>
            <div v-html="dialog.event?.extendedProps.content" />
          </template>
        </BEventSlotRegistrationDialog>

        <FullCalendar ref="cal" :options="options" style="min-height: 70vh">
          <template #eventContent="arg">
            <div
              v-if="viewType == 'timeGridWeek'"
              class="h-full flex flex-col items-start gap-1 overflow-hidden"
              :data-event-slot-id="arg.event.id"
            >
              <div class="font-semibold leading-none">
                {{ arg.event.title }}
              </div>

              <div>
                <BEventSlotBadge
                  :n="arg.event.extendedProps.booked_slots"
                  :total="arg.event.extendedProps.available_slots"
                  :me="arg.event.extendedProps.booked_by_user"
                />
              </div>

              <div
                v-if="arg.event.extendedProps.content"
                class="text-xs"
                v-html="arg.event.extendedProps.content"
              />

              <div class="text-2xs text-balance mt-auto">
                {{
                  formatDateTimeRange(
                    new Date(arg.event.start),
                    new Date(arg.event.end),
                  )
                }}
              </div>
            </div>
            <div
              class="bg-gray-100 rounded-sm w-full whitespace-normal p-0.5"
              v-else
            >
              <div class="font-semibold leading-none">
                {{ arg.event.title }}
              </div>
              <div class="text-center scale-90 pt-1">
                <BEventSlotBadge
                  :n="arg.event.extendedProps.booked_slots"
                  :total="arg.event.extendedProps.available_slots"
                  :me="arg.event.extendedProps.booked_by_user"
                />
              </div>
            </div>
          </template>
        </FullCalendar>
      </main>
    </BLayoutPage>
  </BLayout>
</template>

<style>
.fc-timegrid-event-harness:hover {
  z-index: 9999 !important;
}

.fc-daygrid-event-harness a,
.fc-timegrid-event-harness a {
  cursor: pointer;
}

.fc .fc-timegrid-slot-minor {
  border-top-style: none;
}

.fc .fc-timegrid-slot-label-cushion {
  transform: translateY(50%);
}

/* .fc-button {
	padding: 0px 4px !important;
	height: auto !important;
	line-height: 1.3 !important;
	font-size: 1em !important;
}
.fc-button .fc-icon {
	font-size: 1em !important;
} */
.fc-toolbar-title {
  font-size: 1.25em !important;
}
</style>
