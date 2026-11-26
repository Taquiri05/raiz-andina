module.exports = ({ types: t }) => ({
  visitor: {
    MemberExpression(path) {
      const { object, property, computed } = path.node;
      const esEnv = computed
        ? t.isStringLiteral(property, { value: "env" })
        : t.isIdentifier(property, { name: "env" });

      if (esEnv && t.isMetaProperty(object) &&
          t.isIdentifier(object.meta, { name: "import" }) &&
          t.isIdentifier(object.property, { name: "meta" })) {
        path.replaceWith(t.valueToNode({
          MODE: "test",
          BASE_URL: "/",
          DEV: false,
          PROD: false,
          SSR: false,
          VITE_API_URL: "https://api.example.invalid/api",
        }));
      }
    },
  },
});
