import { useEffect } from 'react'
import MainLayout from './layouts/MainLayout'
import { useDatasourceStore } from './stores/datasourceStore'
import { useConversationStore } from './stores/conversationStore'

export default function App() {
  const fetchDatasources = useDatasourceStore((s) => s.fetchDatasources)
  const fetchConversations = useConversationStore((s) => s.fetchConversations)

  useEffect(() => {
    fetchDatasources()
    fetchConversations()
  }, [fetchDatasources, fetchConversations])

  return <MainLayout />
}
