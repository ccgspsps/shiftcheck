export default {
  devIndicators: false,
  async rewrites() {
    return [
      {
        source: "/api/:p*",
        destination: (process.env.API || "http://127.0.0.1:8100") + "/api/:p*",
      },
    ];
  },
};
