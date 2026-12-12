<template>
  <span>
    <template v-for="(segment, index) in segments" :key="index">
      <a
        v-if="segment.url"
        :href="segment.url"
        target="_blank"
        rel="noopener noreferrer"
        @click.stop
        >{{ segment.text }}</a
      >
      <template v-else>{{ segment.text }}</template>
    </template>
  </span>
</template>

<script>
import { linkifySegments } from '../utils/linkify';

// Text with its http(s) URLs as links, e.g. a wiki link in a description.
export default {
  name: 'LinkifiedText',
  props: {
    text: {
      type: String,
      default: '',
    },
  },
  computed: {
    segments() {
      return linkifySegments(this.text);
    },
  },
};
</script>
