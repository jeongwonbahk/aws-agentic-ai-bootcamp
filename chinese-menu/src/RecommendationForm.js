import React, { useState } from 'react';
import Container from '@cloudscape-design/components/container';
import Header from '@cloudscape-design/components/header';
import SpaceBetween from '@cloudscape-design/components/space-between';
import FormField from '@cloudscape-design/components/form-field';
import Input from '@cloudscape-design/components/input';
import Multiselect from '@cloudscape-design/components/multiselect';
import Button from '@cloudscape-design/components/button';
import menuData from './data/menu.json';

const allergyOptions = Array.from(
  new Set(menuData.flatMap((item) => item.allergens))
)
  .sort()
  .map((allergen) => ({ label: allergen, value: allergen }));

export default function RecommendationForm({ onRecommend, loading }) {
  const [people, setPeople] = useState('');
  const [allergies, setAllergies] = useState([]);
  const [budget, setBudget] = useState('');

  const handleSubmit = () => {
    const n = Number(people) || 0;
    const m = Number(budget) || 0;
    const allergyText = allergies.length
      ? allergies.map((option) => option.value).join(', ')
      : '없음';
    // 폼 입력을 자연어 질문으로 변환해 챗봇 API로 전송
    const question = `인원 ${n}명, 예산 ${m}원, 알레르기 ${allergyText} 제외하고 메뉴 추천해줘`;
    onRecommend(question);
  };

  return (
    <Container header={<Header variant="h2">🍽️ 메뉴 추천 받기</Header>}>
      <SpaceBetween size="l">
        <FormField label="인원수">
          <Input
            type="number"
            inputMode="numeric"
            value={people}
            onChange={({ detail }) => setPeople(detail.value)}
            placeholder="예: 2"
          />
        </FormField>

        <FormField label="알레르기">
          <Multiselect
            selectedOptions={allergies}
            onChange={({ detail }) => setAllergies(detail.selectedOptions)}
            options={allergyOptions}
            placeholder="알레르기 항목 선택"
            deselectAriaLabel={(option) => `${option.label} 선택 해제`}
          />
        </FormField>

        <FormField label="예산 (원)">
          <Input
            type="number"
            inputMode="numeric"
            value={budget}
            onChange={({ detail }) => setBudget(detail.value)}
            placeholder="예: 50000"
          />
        </FormField>

        <Button variant="primary" onClick={handleSubmit} loading={loading} disabled={loading}>
          추천받기
        </Button>
      </SpaceBetween>
    </Container>
  );
}
