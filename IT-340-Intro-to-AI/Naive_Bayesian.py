# -*- coding: utf-8 -*-
"""
Created on Fri Mar 10 11:06:46 2017
@author: xfang13
"""
from os import walk
import numpy as np

seed = 12345
number_of_training_emails = 500
ham_dir = 'Ham'
All_Ham = []

for (dirpath, dirnames, filenames) in walk(ham_dir):
    if filenames != []:
        for ham in filenames:
            with open(dirpath+'\\'+ham) as f:
                #read the file as a big string
                All_Ham.append(f.read())

spam_dir = 'Spam'
All_Spam = []
for (dirpath, dirnames, filenames) in walk(spam_dir):
    if filenames != []:
        for spam in filenames:
            with open(dirpath+'\\'+spam,encoding='utf-8') as f:
                #read the file as a big string
                All_Spam.append(f.read())

randomState = np.random.RandomState(seed)
randomState.shuffle(All_Ham)
randomState.shuffle(All_Spam)
training_data = All_Ham[:number_of_training_emails] + All_Spam[:number_of_training_emails]
testing_data = All_Ham[number_of_training_emails:] + All_Spam[number_of_training_emails:]
#important: use .split() to separate the words

#@author: Ben Goering and Jimmy Schade
training_labels = [0] * number_of_training_emails + [1] * number_of_training_emails
testing_labels = [0] * (len(All_Ham) - number_of_training_emails) + [1] * (len(All_Spam) - number_of_training_emails)

m = len(training_data)
num_ham = training_labels.count(0)
num_spam = training_labels.count(1)
p_ham = num_ham/m
p_spam = num_spam/m
ham_count = {}
spam_count = {}

#prediction model
def classify(email):
    p0 = p_ham
    p1 = p_spam

    for w in set(email.split()):
        p0 = p0 * (ham_count.get(w,0) + 1) / (num_ham + 2)
        p1 = p1 * (spam_count.get(w,0) + 1) / (num_spam + 2)

        total = p0 + p1
        p0 = p0 / total
        p1 = p1 / total

    if p0 < p1:
        return 1
    else:
        return 0

#gets the actual answer
for email, y, in zip(training_data, training_labels):
    for w in set(email.split()):
        if y == 0:
            ham_count[w] = ham_count.get(w,0) + 1
        if y == 1:
            spam_count[w] = spam_count.get(w,0) + 1

#tests prediction model
true_pos = true_neg = false_pos = false_neg = total = 0
for email, y in zip(testing_data, testing_labels):
    predicted = classify(email)

    if y == 1 and predicted == 1:
        true_pos += 1
        total += 1
    elif y == 0 and predicted == 0:
        true_neg += 1
        total += 1
    elif y == 0 and predicted == 1:
        false_pos += 1
        total += 1
    else:
        false_neg += 1
        total += 1

accuracy = (true_pos + true_neg) / total
precision = true_pos / (true_pos + false_pos) if (true_pos + false_pos) > 0 else 0.0
recall = true_pos / (true_pos + false_neg) if (true_pos + false_neg) > 0 else 0.0
f1_score = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

print(f'Accuracy: {accuracy:.2f}')
print(f'Precision: {precision:.2f}')
print(f'Recall: {recall:.2f}')
print(f'F1-score: {f1_score:.2f}')

#proof
print(f'\nSpam caught: {true_pos} / {true_pos + false_neg}')
print(f'Ham correct: {true_neg} / {true_neg + false_pos}')

print("Common words:")
print('word     ham  spam')
for w in ['and', 'you', 'please']:
    print(w, '   ', ham_count.get(w, 0), ' ', spam_count.get(w, 0))