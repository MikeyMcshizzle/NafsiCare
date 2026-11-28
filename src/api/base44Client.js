function createLocalEntity(entityName) {
  const storageKey = `nafsi_mock_${entityName}`;

  const readAll = () => {
    try {
      return JSON.parse(localStorage.getItem(storageKey) || "[]");
    } catch {
      return [];
    }
  };

  const writeAll = (items) => {
    localStorage.setItem(storageKey, JSON.stringify(items));
  };

  return {
    list: async () => readAll(),
    filter: async (query = {}) => {
      const items = readAll();
      return items.filter((item) =>
        Object.entries(query).every(([k, v]) => item[k] === v)
      );
    },
    get: async (id) => readAll().find((item) => item.id === id) || null,
    create: async (payload) => {
      const items = readAll();
      const newItem = {
        id: crypto.randomUUID(),
        created_date: new Date().toISOString(),
        ...payload,
      };
      writeAll([newItem, ...items]);
      return newItem;
    },
    update: async (id, payload) => {
      const items = readAll();
      const updated = items.map((item) =>
        item.id === id ? { ...item, ...payload, updated_date: new Date().toISOString() } : item
      );
      writeAll(updated);
      return updated.find((item) => item.id === id);
    },
    delete: async (id) => {
      const items = readAll().filter((item) => item.id !== id);
      writeAll(items);
      return { success: true };
    },
  };
}

const entitiesProxy = new Proxy(
  {},
  {
    get(_, entityName) {
      return createLocalEntity(String(entityName));
    },
  }
);

export const base44 = {
  entities: entitiesProxy,
  integrations: {
    Core: {
      InvokeLLM: async ({ prompt }) => {
        console.warn("Mock InvokeLLM called with:", prompt);
        return { result: "Local mock AI response — connect your backend API endpoint here." };
      },
      UploadFile: async ({ file }) => ({
        file_url: URL.createObjectURL(file),
      }),
    },
  },
  functions: {
    invoke: async (name, payload) => {
      console.warn(`Mock function '${name}' called with:`, payload);
      return { data: null };
    },
  },
};
