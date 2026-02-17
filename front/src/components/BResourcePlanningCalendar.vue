<script setup lang="ts">
import { useLocalStorage } from "@vueuse/core";
import { createResource } from "frappe-ui";
import { reactive, ref, toRaw, watch } from "vue";

import { Resource } from "@/types";
import type { Calendar, CalendarOptions } from "@fullcalendar/core";
import { useRouter } from "vue-router";
import frFrLocale from "@fullcalendar/core/locales/fr";
import interactionPlugin from "@fullcalendar/interaction";
import resourceTimelinePlugin from "@fullcalendar/resource-timeline";
import FullCalendar from "@fullcalendar/vue3";

const RESOURCE_KEY = "booking_resource";
const router = useRouter();

const eventsRes: Resource<any[]> = createResource({
  url: "bookings.ui.api.get_events_for_portal_calendar",
  onSuccess: () => {
    const events = toRaw(eventsRes.data);
    const [mn, mx] = getMinMaxTimes(events || []);
    // Sadly this causes datesSet to be executed twice.
    options.slotMinTime = mn;
    options.slotMaxTime = mx;
    options.events = events || [];
  },
});

// Persisted filter selection
const selectedItemGroup = useLocalStorage("resourcePlanningCalendar_selectedItemGroup", "");

const resources: Resource<any[]> = createResource({
  url: "bookings.ui.api.get_resources",
});

// Resource to fetch all available item groups for the dropdown
const itemGroupsRes: Resource<any[]> = createResource({
  url: "bookings.ui.api.list_resources",
  auto: true,
  onSuccess: (data) => {
    if (data) {
      // Extract unique item_groups from resources
      const groupsSet = new Set<string>();
      data.forEach((item: any) => {
        if (item.resource?.item_group) {
          groupsSet.add(item.resource.item_group);
        }
      });

      itemGroupOptions.value = [
        { label: "Tous les groupes", value: null },
        ...Array.from(groupsSet).sort().map(group => ({ label: group, value: group }))
      ];
    }
  }
});

const cal = ref<{ getApi(): Calendar }>();

const viewType = ref();

// Available item groups for dropdown (we'll populate this from the initial resource fetch)
const itemGroupOptions = ref<Array<{label: string, value: string}>>([]);

// Function to refresh calendar resources when filter changes
function refreshResources() {
  if (cal.value) {
    cal.value.getApi().refetchResources();
  }
}

// Watch for item group changes and refresh resources
watch(selectedItemGroup, () => {
  refreshResources();
});

function get_resource_area_columns() {
  return [
    {
      headerContent: "Ressources Réservables",
      field: "title",
      cellContent: (arg) => {
        const props = arg.resource.extendedProps;
        const route = props.route || arg.resource.id;
        const a = document.createElement("a");
        a.textContent = arg.resource.title;
        a.href = `/bookings-ui/resource/${route}`;
        a.className = "fc-resource-link";
        a.addEventListener("click", (e) => {
          e.preventDefault();
          router.push({ name: "Resource", params: { resourceId: route } });
        });
        return { domNodes: [a] };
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
  initialDate: new Date().toISOString().split("T")[0],

  allDayContent: "",
  validRange: () => {
    return { start: new Date().toISOString().split("T")[0] };
  },
  dateClick: (arg) => {
    if (!arg.resource) return;
    const props = arg.resource.extendedProps;
    const route = props.route || arg.resource.id;
    const dateStr = arg.date.toISOString().split("T")[0];
    const query: Record<string, string> = { r: route, d: dateStr };
    if (props.default_uom) {
      query.u = props.default_uom;
    }
    router.push({ name: "Book", query });
  },
  // eventClick:
  // datesSet:
  // eventClassNames: "",
  // eventMinHeight: 10,
  eventBackgroundColor: "#000",

  resourceAreaColumns: get_resource_area_columns(),
  expandRows: true,
  resources: async function (parameters, callback) {
    const filters = [];
    if (selectedItemGroup.value && selectedItemGroup.value !== "") {
      filters.push(["Booking Resource", "item_group", "=", selectedItemGroup.value]);
    }

    await resources.fetch({
      doctype: "Resource Booking",
      resource: RESOURCE_KEY,
      filters: filters.length > 0 ? JSON.stringify(filters) : null
    });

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
  <div>
    <div class="mb-4">
      <select
        v-model="selectedItemGroup"
        class="w-64 p-2 border border-gray-300 rounded"
      >
        <option value="">Tous les groupes</option>
        <option
          v-for="option in itemGroupOptions.slice(1)"
          :key="option.value"
          :value="option.value"
        >
          {{ option.label }}
        </option>
      </select>
    </div>
    <FullCalendar ref="cal" :options="options" class="mb-5" />
  </div>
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

/* Resource label: fill entire cell, show pointer */
.fc-datagrid-cell .fc-resource-link {
  display: block;
  padding: 8px;
  margin: -8px;
  color: inherit;
  text-decoration: none;
  cursor: pointer;
}

.fc-datagrid-cell .fc-resource-link:hover {
  text-decoration: underline;
}

/* Pointer cursor on timeline date cells */
.fc-timeline-slot-frame {
  cursor: pointer;
}
</style>
