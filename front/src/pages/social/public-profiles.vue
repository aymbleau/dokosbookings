<script setup>
import BHeader from "@/components/BHeader.vue";
import BIcon from "@/components/BIcon.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutBasicGrid from "@/components/BLayoutBasicGrid.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
import BProfileMeta from "@/components/widgets/BProfileMeta.vue";
import { formatDateShort } from "@/composables/datetime";
import { useCachedResource } from "@/composables/resource";

const { data: profiles } = useCachedResource(
  "bookings.ui.api.list_published_profiles",
);
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Trombinoscope" />

      <BLayoutBasicGrid child-size="400px">
        <article
          v-for="profile in profiles"
          class="grid items-start"
          style="grid-template-columns: auto 1fr"
        >
          <img
            v-if="profile.user_image"
            class="size-24 rounded object-cover"
            :src="profile.user_image"
          />
          <div
            v-else
            class="size-24 rounded bg-gray-200 p-4 grid place-items-center"
          >
            <BIcon name="user" />
          </div>

          <div class="flex flex-col px-4 py-1">
            <div class="font-semibold text-xl truncate mb-1">
              {{ profile.full_name }}
            </div>

            <BProfileMeta
              v-if="profile.email"
              email
              label="Mail"
              icon="mail"
              :value="profile.email"
            />
            <BProfileMeta
              v-if="profile.phone"
              tel
              label="Phone"
              icon="phone"
              :value="profile.phone"
            />
            <BProfileMeta
              v-if="profile.website"
              link
              label="Website"
              icon="globe"
              :value="profile.website"
            />
            <BProfileMeta
              v-if="profile.birth_date"
              label="Birth Date"
              icon="calendar"
              :value="formatDateShort(new Date(profile.birth_date))"
            />

            <p v-if="profile.bio" class="whitespace-pre-wrap mt-2">
              {{ profile.bio }}
            </p>
            <p v-if="profile.interest" class="whitespace-pre-wrap mt-2 text-sm">
              {{ profile.interest }}
            </p>
          </div>
        </article>
      </BLayoutBasicGrid>
    </BLayoutPage>
  </BLayout>
</template>
