<script setup lang="ts">
import { FeatherIcon, createResource } from "frappe-ui";
import { BBadge, BLayoutGrid } from "@/dokos-ui";
import { computed } from "vue";

interface my_badge_t {
  name: string;
  badge_type: string;
  status: "Active" | "Expired" | "Cancelled";
  expiration_date: string | null;
  creation: string;
}

const badges = createResource({
  url: "bookings.ui.api.list_my_badges",
  auto: true,
});

const items = computed<my_badge_t[]>(() => badges.data || []);

const noBadgeParts = __("Check the {0} to find out how to get one.", ["\u0001"]).split("\u0001");

function formatDate(iso: string | null): string {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleDateString(undefined, { dateStyle: "medium" });
  } catch {
    return iso;
  }
}

function expiryHint(b: my_badge_t): { tone: "neutral" | "warning"; label: string } | null {
  if (b.status !== "Active" || !b.expiration_date) return null;
  const days = Math.round(
    (new Date(b.expiration_date).getTime() - Date.now()) / 86_400_000,
  );
  if (days < 0) return { tone: "neutral", label: __("Expired on {0}", [formatDate(b.expiration_date)]) };
  if (days <= 30)
    return {
      tone: "warning",
      label: days === 1 ? __("Expires in {0} day", [days]) : __("Expires in {0} days", [days]),
    };
  return { tone: "neutral", label: __("Valid until {0}", [formatDate(b.expiration_date)]) };
}
</script>

<template>
  <section>
    <div v-if="!items.length" class="text-sm text-gray-600">
      {{ __("You do not have any badges yet.") }}
      {{ noBadgeParts[0] }}<RouterLink :to="{ name: 'Resources' }" class="underline">{{ __("resources") }}</RouterLink>{{ noBadgeParts[1] }}
    </div>

    <BLayoutGrid v-else>
      <div
        v-for="b in items"
        :key="b.name"
        class="rounded-lg border p-3 flex flex-col gap-2"
        :class="b.status === 'Active' ? 'border-green-500/40 bg-green-50/40' : 'border-gray-300 bg-gray-50/60'"
      >
        <div class="flex items-center gap-2">
          <FeatherIcon name="award" class="!size-6" />
          <div class="flex-1 font-medium">{{ b.badge_type }}</div>
          <BBadge v-if="b.status === 'Active'" theme="green" variant="subtle" size="md">
            <FeatherIcon name="check-circle" class="!size-3 mr-1" />
            {{ __("Active") }}
          </BBadge>
          <BBadge v-else-if="b.status === 'Expired'" theme="gray" variant="subtle" size="md">
            <FeatherIcon name="x-circle" class="!size-3 mr-1" />
            {{ __("Expired") }}
          </BBadge>
          <BBadge v-else theme="red" variant="subtle" size="md">
            <FeatherIcon name="slash" class="!size-3 mr-1" />
            {{ __("Cancelled") }}
          </BBadge>
        </div>

        <div
          v-if="expiryHint(b)"
          class="text-xs"
          :class="expiryHint(b)?.tone === 'warning' ? 'text-orange-600' : 'text-gray-600'"
        >
          {{ expiryHint(b)?.label }}
        </div>
        <div v-else-if="b.status === 'Active'" class="text-xs text-gray-600">
          {{ __("No expiry") }}
        </div>
      </div>
    </BLayoutGrid>
  </section>
</template>
