<script setup lang="ts">
import { createResource } from "frappe-ui";
import { reactive, ref } from "vue";

import type { Calendar, CalendarOptions } from "@fullcalendar/core";
import frFrLocale from "@fullcalendar/core/locales/fr";
import interactionPlugin from "@fullcalendar/interaction";
import resourceTimelinePlugin from "@fullcalendar/resource-timeline";
import FullCalendar from "@fullcalendar/vue3";
import { Resource } from "@/types";

const eventsRes: Resource<any[]> = createResource({
	url: "bookings.ui.api.get_events_for_portal_calendar",
	onSuccess: () => {
		const events = eventsRes.data;

		const [mn, mx] = getMinMaxTimes(events || []);

		options.slotMinTime = mn;
    options.slotMaxTime = mx;
		options.events = events || [];
	},
});

const resources: Resource<any[]> = createResource({
	url: "frappe.desk.calendar.get_resource_ids",
});

const cal = ref<{ getApi(): Calendar }>();

const viewType = ref();

function get_resource_area_columns() {
	return [
		{
			headerContent: "Ressources Réservables",
			field: "title",
			cellContent: (arg) => {
				return arg.resource.title
			},
		},
	];
}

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

const options = reactive<CalendarOptions>({
	events: [] as any[],
	locale: frFrLocale,
	schedulerLicenseKey: "GPL-My-Project-Is-Open-Source",

	plugins: [resourceTimelinePlugin, interactionPlugin],
	initialView: "resourceTimelineWeek",
	contentHeight: "auto",
	headerToolbar: {
		right: "prev,title,next",
		left: "today",
	},

	showNonCurrentDates: true,
	displayEventTime: false,
	editable: false,
	selectable: false,

	// firstDay: this.get_first_day(),
	// timeZone: this.get_time_zone(),
	initialDate: new Date().toISOString().split("T")[0] ,

	allDayContent: "",
	validRange: () => {
		return { start: new Date().toISOString().split("T")[0] };
	},
	// dateClick:
	// eventClick:
	// datesSet:
	// eventClassNames: "",
	// eventMinHeight: 10,
	eventBackgroundColor: "#000",

	resourceAreaColumns: get_resource_area_columns(),
	expandRows: true,
	resources: async function (parameters, callback) {
		await resources.fetch({
			doctype: "Item Booking",
			resource: "item",
		})
		callback(resources.data || []);
	},

	viewDidMount: (arg) => (viewType.value = arg.view.type),
	datesSet: (arg) => {
		eventsRes.fetch({
			start: arg.startStr,
			end: arg.endStr,
		});
	},
});

</script>

<template>
	<FullCalendar ref="cal" :options="options" class="mb-5">
		<!-- <template #eventContent="arg">
			<div v-if="viewType == 'timeGridWeek'" class="h-full flex flex-col items-start gap-1 overflow-hidden"
				:data-event-slot-id="arg.event.id">
				<div class="font-semibold leading-none">
					{{ arg.event.title }}
				</div>

				<div v-if="arg.event.extendedProps.content" class="text-xs" v-html="arg.event.extendedProps.content" />

				<div class="text-2xs text-balance mt-auto">
					{{
						formatDateTimeRange(
							new Date(arg.event.start),
							new Date(arg.event.end),
						)
					}}
				</div>
			</div>
			<div class="bg-gray-100 rounded-sm w-full whitespace-normal p-0.5" v-else>
				<div class="font-semibold leading-none">
					{{ arg.event.title }}
				</div>
			</div>
		</template> -->
	</FullCalendar>
</template>

<style>
:root {
	--gray-200: #ededed;
	--gray-500: #999999;
	--fc-page-bg-color: var(--bg-color);
	--fc-neutral-text-color: var(--text-muted);
	--fc-button-bg-color: #ffff;
	--fc-button-text-color: #000;
	--fc-button-border-color: var(--gray-500);
	--fc-button-active-bg-color: #000;
	--fc-button-active-border-color: #000;
	--fc-button-hover-bg-color: #000;
	--fc-button-hover-border-color: #000;
	--fc-button-text-active-color: #fff;
}

.fc-toolbar.fc-header-toolbar {
	font-size: 0.8rem;
}

.fc-toolbar-title {
	display: inline-block;
	vertical-align: middle;
	padding: 0 1rem;
}

.fc-scroller {
	overflow: auto hidden !important;
	height: auto !important;
	scrollbar-width: thin;
	scrollbar-color: var(--gray-500) var(--gray-200);
}

.fc-event {
	border-color: transparent;
	border-radius: 4px;
	box-shadow: 0 0 0 1px var(--neutral);
	margin: 2px 0px;
}

.fc-button.fc-button-active,
.fc-button:hover {
	color: #fff !important;
}

</style>
