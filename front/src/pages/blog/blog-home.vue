<script setup lang="ts">
import BProfileMeta from "@/components/widgets/BProfileMeta.vue";
import { formatDate } from "@/composables/datetime";
import { useCachedResource } from "@/composables/resource";
import { usePortalSettings } from "@/composables/settings";
import { BBadge, BCoverButton, BHeader, BLayout, BLayoutGrid, BLayoutPage, BRichCard, BRichCardBadge } from "@/dokos-ui";

const bps = usePortalSettings()

const { data: posts } = useCachedResource<any[]>(
  "bookings.ui.api.list_blog_posts",
);
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader :title="bps?.blog_title || __('News')" />

      <article v-if="posts?.[0]" class="grid grid-cols-12 gap-6 items-center group relative">
        <div v-if="posts[0].cover_image" class="w-full h-full aspect-[2] col-span-5">
          <img
            class="w-full h-full rounded shadow-lg object-contain p-2 object-top transform transition-transform duration-200 group-hover:scale-105"
            :src="posts[0].cover_image"
          />
        </div>

        <div class="flex flex-col px-4 py-1 col-span-7">
          <div class="mb-2">
            <BBadge theme="primary" size="sm">
              {{ __("Featured article") }}
            </BBadge>
          </div>
          <div class="font-bold text-3xl truncate mb-1">
            {{ posts[0].title }}
          </div>
          <BProfileMeta
            class="!text-lg"
            :label="__('Author')"
            icon="user"
            :value="posts[0].full_name"
          />
          <BProfileMeta
            class="!text-lg"
            :label="__('Published on')"
            icon="calendar"
            :value="formatDate(new Date(posts[0].published_on))"
          />
        </div>

        <BCoverButton :to="{ name: 'Blog Post', params: { postId: posts[0].route } }" />
      </article>

      <hr>

      <BLayoutGrid v-if="posts?.length > 1">
        <BRichCard
          :title="post.title"
          :subtitle="post.full_name"
          :image="post.cover_image"
          :to="{ name: 'Blog Post', params: { postId: post.route } }"
          v-for="post in posts.slice(1)"
        >
          <template #chips>
            <BRichCardBadge>
              <BProfileMeta
                :label="__('Published on')"
                icon="calendar"
                :value="formatDate(new Date(post.published_on))"
              />
            </BRichCardBadge>
          </template>

          <p
            v-if="post.content"
            class="m-2 mt-0 text-sm max-h-16 overflow-hidden overflow-ellipsis line-clamp-4"
          >
            {{ post.content }}
          </p>
        </BRichCard>
      </BLayoutGrid>
    </BLayoutPage>
  </BLayout>
</template>
